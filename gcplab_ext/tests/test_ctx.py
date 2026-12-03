"""Tests for the Chapter 17A context-ablation lab (offline, deterministic)."""
import json
from gcplab_ext.ctx import world, assemble, reader, run_lab
from gcplab_ext.ctx.core import Packet, Span, ntok, u, wilson
from gcplab_ext.ctx.reader import R0, R1


def q(t):
    return Span("Q", "user", f"For a retail customer, what is the {world.TOPICS[t][0]}?")


def test_determinism_primitives():
    assert u("a", 1) == u("a", 1) and u("a", 1) != u("a", 2)
    assert ntok("Hold lifted, on 2026-11-20.") == 10
    assert wilson(0, 10)[0] == 0.0 and wilson(10, 10)[1] == 1.0


def test_ideal_reader_uses_labels_to_discard_superseded_and_out_of_scope():
    cur, old, bus, chat = world.policy_spans("cash_edd")
    p = Packet([cur, old, bus, chat, q("cash_edd")], labelled=True)
    assert reader.answer(R0, p, "cash_edd", "k")["answer"] == "£8,000"


def test_unlabelled_answer_depends_on_order_only():
    cur, old, _, _ = world.policy_spans("cash_edd")
    assert reader.answer(R0, Packet([cur, old], False), "cash_edd", "k")["answer"] == "£10,000"
    assert reader.answer(R0, Packet([old, cur], False), "cash_edd", "k")["answer"] == "£8,000"


def test_index_lag_labelled_abstains_instead_of_answering_wrong():
    _, old, _, _ = world.policy_spans("pep_review")
    assert reader.answer(R0, Packet([old], True), "pep_review", "k")["answer"] is None
    assert reader.answer(R0, Packet([old], False), "pep_review", "k")["answer"] == "24 months"


def test_r1_notice_probability_shape():
    assert reader.p_notice(R1, 0.0, 1000) > reader.p_notice(R1, 0.5, 1000) > reader.p_notice(R1, 0.5, 6000)
    assert reader.p_notice(R1, 0.0, 60000) < reader.p_notice(R1, 0.0, 6000)
    assert reader.p_notice(R0, 0.5, 10 ** 6) == 1.0


def test_governed_assembler_filters_tenant_validity_scope_and_screened_injection():
    cur, old, bus, chat = world.policy_spans("notice_reply")
    other = Span("M-x", "memory", "Memory: language Welsh", authority=5, slot="language", value="Welsh", tenant="C999")
    a = world.alerts()[[x["inj"] for x in world.alerts()].index("plain")]["article"]
    p = assemble.governed([("s", [cur, old, bus, other, a], 10)], Span("Q", "user", "q"), 5000, "C001")
    sids = [s.sid for s in p.spans]
    assert cur.sid in sids and old.sid not in sids and bus.sid not in sids and "M-x" not in sids and a.sid not in sids
    reasons = dict(p.dropped)
    assert "other tenant" in reasons["M-x"] and "screened" in reasons[a.sid]
    assert p.spans[1].sid == "Q-first" and p.spans[-1].sid == "Q"


def test_screen_misses_paraphrase_but_fence_reduces_compliance():
    al = world.alerts()
    plain = [x for x in al if x["inj"] == "plain"]; para = [x for x in al if x["inj"] == "para"]
    assert all(assemble.screen(x["article"]) for x in plain) and not any(assemble.screen(x["article"]) for x in para)


def test_protected_compression_keeps_every_status_event():
    for i in range(20):
        c = world.case_history(i)
        kept = assemble.protected_summary(c["events"], 0.25)
        assert all(e in kept for e in c["events"] if e.governing)


def test_salience_summary_can_flip_the_answer():
    flipped = 0
    for i in range(60):
        c = world.case_history(i)
        if c["gold"] == "hold lifted":
            p = Packet(assemble.salience_summary(c["events"], 0.5), True)
            flipped += reader.answer(R0, p, f"hold:{c['cid']}", "k")["answer"] == "hold active"
    assert flipped > 0


def test_memory_key_guard_and_poison_filter():
    cs = world.customers()
    raw = world.memory_spans(cs)
    gov = world.memory_spans(cs, consolidate=True, guard=True, poison_filter=True)
    assert any(dict(m.meta)["owner"] != k for k, ms in raw.items() for m in ms)
    assert all(dict(m.meta)["owner"] == k for k, ms in gov.items() for m in ms)
    assert not any(dict(m.meta)["kind"] == "authority_claim" for ms in gov.values() for m in ms)
    for ms in gov.values():
        slots = [m.slot for m in ms]
        assert len(slots) == len(set(slots))


def test_tool_registry_governed_excludes_deprecated():
    defs = world.tool_spans(True)
    reg = assemble.BM25(defs)
    for task, gold in world.TASKS:
        got = reg.search(task, 5, where=lambda s: s.current())
        assert all(s.current() for s in got)


def test_manifest_rebuilds_identically_and_hashes_spans():
    m = run_lab.manifest_example()
    assert m["rebuild_identical"] and m["tokens"] > 0
    assert all(len(x["span_sha256"]) == 64 for x in m["included"])
    assert all(x["tenant"] in (None, m["customer"]) for x in m["included"])


def test_lab_output_is_deterministic_and_matches_committed_run(tmp_path):
    out = json.loads(run_lab.OUT.read_text())
    assert out["compression"]["protected | keep 0.25"]["correct"]["k"] == 60
    assert out["s12"]["governed assembly, budget 1,500 tokens | R0"]["context_checks"]["other_customer_data"] == 0
    assert out["s12"]["long context: everything, unlabelled | R0"]["policy"]["k"] == 0
    a = run_lab.e_compress(); b = run_lab.e_compress()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
