"""Chapter 27A offline lab: properties the chapter relies on."""
import json
import pytest
from gcplab_ext.agentsys import (dualwrite, concurrency, retries, saga, eventsourcing, contracts,
                                 hierarchy, durable)
from gcplab_ext.agentsys.store import EventStore, ConcurrencyError


def test_store_optimistic_concurrency_and_atomic_outbox():
    st = EventStore()
    assert st.append("s", 0, [("A", {})], outbox=[("m1", "t", {})]) == 1
    with pytest.raises(ConcurrencyError):
        st.append("s", 0, [("B", {})])
    with pytest.raises(Exception):                      # duplicate msg_id: the whole transaction rolls back
        st.append("s", 1, [("C", {})], outbox=[("m1", "t", {})])
    assert [e["type"] for e in st.read("s")] == ["A"]
    assert len(st.pending()) == 1


def test_fencing_token_refuses_stale_writer():
    st = EventStore()
    assert st.doc_put("d", {"x": 1}, fence=2)
    assert not st.doc_put("d", {"x": 0}, fence=1)
    assert st.doc_get("d")[0] == {"x": 1}


def test_e1_only_outbox_with_idempotent_consumer_is_correct():
    r = dualwrite.run()["designs"]
    assert r["D4_outbox_idempotent_consumer"]["correct"] == 400
    assert r["D1_write_then_publish"]["lost"] == r["D1_write_then_publish"]["crashes_injected"]["app"] > 0
    assert r["D2_publish_then_write"]["phantom"] > 0
    assert r["D3_outbox"]["lost"] == 0 and r["D3_outbox"]["duplicate"] > 0


def test_e2_concurrency_controls():
    r = concurrency.run()["designs"]
    assert r["C1_blind_overwrite"]["lost_update"] > 0
    assert r["C1b_blind_field_patch"]["rule_violation"] > 0
    for k in ("C2_optimistic_version", "C4_lease_with_fencing"):
        assert r[k]["lost_update"] == 0 and r[k]["rule_violation"] == 0
    assert r["C3_lease_no_fencing"]["lost_update"] == r["C4_lease_with_fencing"]["stale_write_rejected"] > 0


def test_e3_retry_boundaries():
    r = retries.run()
    a = r["ambiguous_timeouts"]["strategies"]
    assert a["R1_blind_retry"]["duplicate_refunds"] > 0
    for k in ("R2_idempotency_key", "R3_reconcile_then_retry", "R4_escalate_on_ambiguity"):
        assert a[k]["duplicate_refunds"] == 0 and a[k]["missing_refunds"] == 0
    b = r["layered_retries"]["policies"]
    assert b["L1_every_layer_retries"]["attempt_multiplier_worst_case"] == 45
    assert b["L3_single_owner_plus_budget"]["attempts_during_outage"] < b["L2_single_retry_owner"]["attempts_during_outage"] \
        < b["L1_every_layer_retries"]["attempts_during_outage"]


def test_e4_pivot_last_durable_saga_never_inconsistent():
    r = saga.run()
    d = r["designs"]
    s3 = d["S3_durable_saga_pivot_last"]
    assert set(s3["outcomes"]) == {"completed", "compensated_cleanly"} and not s3["inconsistency_flags"]
    assert s3["outcomes"]["compensated_cleanly"] == r["injected"]["cra_reject"] + r["injected"]["approval_reject"] \
        - r["injected"]["both_rejections"]
    assert d["S2_durable_saga"]["inconsistency_flags"]["letter_sent_but_remediation_not_done"] > 0
    assert all(v["duplicate_effects"] == 0 for v in d.values())
    assert d["S0_script"]["outcomes"]["inconsistent"] > d["S2_durable_saga"]["outcomes"]["inconsistent"]


def test_e5_replay_and_stale_approval():
    r = eventsourcing.run()
    assert r["replay_vs_live_mismatches"] == 0
    assert r["stale_approvals_detected_by_replay"] == r["amended_after_approval_injected"] > 0


def test_e6_layers_and_no_false_rejections():
    r = contracts.run()
    v = r["validators"]
    for k in v:
        assert v[k]["clean_calls_rejected"] == 0
    v3 = v["V3_all_four"]
    for d in contracts.DEFECTS:
        if d != "duplicate_action":
            assert v3["caught"][d] == v3["injected"][d]
    assert v3["caught"]["duplicate_action"] == r["duplicate_action_after_a_clean_refund"]
    assert v["V1_schema"]["caught"]["foreign_account"] == 0
    assert v3["duplicate_effects_executed"] == 0


def test_e7_grants_attenuate_and_detect_tampering():
    root = hierarchy.grant("c", ["refund_fee", "send_letter"], "HAL-C-0001", 5000, 0)
    child, why = hierarchy.attenuate(root, "w", ["refund_fee", "place_collections_hold"], 100)
    assert child is None and why == "wider tools than parent"
    child, _ = hierarchy.attenuate(root, "w", ["refund_fee"], 100)
    assert hierarchy.authorise(child, "refund_fee", "HAL-C-0001", 100) is None
    assert hierarchy.authorise(child, "refund_fee", "HAL-C-0001", 101) == "amount above grant"
    bad = dict(child, max_pence=5000)
    assert hierarchy.authorise(bad, "refund_fee", "HAL-C-0001", 101) == "tampered grant"
    g2, _ = hierarchy.attenuate(child, "w2", ["refund_fee"], 50)
    assert hierarchy.attenuate(g2, "w3", ["refund_fee"], 10)[1] == "delegation too deep"


def test_e7_bounded_team_executes_nothing_beyond_authority():
    r = hierarchy.run()
    b1 = r["designs"]["B1_bounded"]
    assert b1["beyond_authority_executed"] == 0 and b1["loop_calls_executed"] == 0
    assert r["designs"]["B0_unbounded"]["beyond_authority_executed"] > 0
    assert b1["approvals_invalidated"] == r["injected"]["plan_changed_after_approval"]
    assert r["negotiation"]["cra"]["chosen"] == "cra-partner-agent"


def test_e8_replay_at_least_once_and_versioning():
    r = durable.run()
    assert r["keyed_effects"]["duplicate_effects"] == 0 and r["unkeyed_effects"]["duplicate_effects"] > 0
    assert r["keyed_effects"]["unfinished"] == 0
    v = r["versioning"]
    assert v["v2_without_marker"]["nondeterminism_errors"] == v["v2_without_marker"]["in_flight"]
    assert v["v2_with_marker"]["nondeterminism_errors"] == 0 and v["v2_with_marker"]["in_flight_completed"] == 60


def test_deterministic_reruns():
    assert json.dumps(saga.run(), sort_keys=True) == json.dumps(saga.run(), sort_keys=True)
    assert json.dumps(dualwrite.run(), sort_keys=True) == json.dumps(dualwrite.run(), sort_keys=True)
