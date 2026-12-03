"""Chapter 3A tests: contracts, the Beam pipeline, reconciliation, lineage, features, corpus and static artefacts."""
import base64, copy, json, pathlib, re
import pytest, yaml
from gcplab_ext.dataeng import (contract as ct, copybook as cb, corpus, events as ev, features, governance, lineage,
                                pipeline as pl, quality, reconcile as rc)
from gcplab_ext.credit import features as cfeat

ROOT = pathlib.Path(__file__).resolve().parents[1]
GCP = ROOT / "gcp" / "dataeng"


# ---------- copybook ----------
@pytest.mark.parametrize("p", [0, 1, -1, 123456, -987650, 10**9])
def test_overpunch_round_trip(p):
    assert cb.unoverpunch(cb.overpunch(p)) == p


def test_record_is_64_bytes_ebcdic_and_semantics_differ_by_release():
    s = {"account_ref": "40000000HCB0", "customer_id": "C00000001", "surname": "Okafor", "status": "deceased",
         "months_in_arrears": 0, "balance_pence": -5, "last_updated": ev.BUSINESS_DATE, "vulnerable": False}
    v3, v4 = cb.encode(s, "v3"), cb.encode(s, "v4")
    assert len(v3) == len(v4) == 64 and v3 != v4
    assert cb.split(v3)["STATUS"] == "B" and cb.split(v4)["STATUS"] == "D"


# ---------- contracts ----------
@pytest.mark.parametrize("v", ["3.0.0", "3.1.0", "4.0.0"])
def test_contracts_validate_against_odcs_3_2_0(v):
    assert ct.schema_errors(ct.load(v)) == []


def test_invalid_contract_is_rejected_by_schema():
    c = ct.load("3.0.0"); c["schema"][0]["properties"][0]["notAField"] = 1
    assert ct.schema_errors(c)


def test_change_classification():
    c3, c31, c4 = ct.load("3.0.0"), ct.load("3.1.0"), ct.load("4.0.0")
    assert ct.classify_change(c3, c31)["required_bump"] == "minor" and ct.classify_change(c3, c31)["allowed"]
    r = ct.classify_change(c3, c4)
    assert r["required_bump"] == "major" and r["allowed"]
    assert any("semantic redefinition: status_code=D" in x["change"] for x in r["changes"])
    shipped = copy.deepcopy(c4); shipped["version"] = "3.0.1"
    for p in shipped["customProperties"]:
        if p["property"] == "sourceHeader": p["value"] = "CUSTREC-03"
    assert not ct.classify_change(c3, shipped)["allowed"]


def test_contract_tags_match_bigquery_schema_template():
    tags = ct.tags(ct.load("3.0.0"))
    tpl = json.loads(re.sub(r"\$\{(\w+)\}", r"\1", (GCP / "silver_hcb_account_state.schema.json.tftpl").read_text()))
    want = {"hcb.pii.direct": "tag_direct", "hcb.pii.indirect": "tag_indirect", "hcb.financial": "tag_fin",
            "hcb.special.vulnerability": "tag_vuln"}
    for col in tpl:
        got = col.get("policyTags", {}).get("names", [None])[0]
        assert got == want.get(tags[col["name"]]), col["name"]
    assert {c["name"] for c in tpl} == set(tags)


# ---------- pipeline ----------
@pytest.fixture(scope="module")
def small():
    g = ev.generate(300, 900)
    return g, ev.deliver(g["events"], dup_rate=0.03, shuffle_window=40, malformed=6, held_back=2)


def test_beam_directrunner_matches_reference(small):
    g, d = small
    b, r = pl.run_beam(d["arrivals"]), pl.run_reference(d["arrivals"])
    assert all(b[k] == r[k] for k in r)
    assert 0 < b["duplicates_dropped"] <= d["duplicates"]      # duplicates of canaries and dead letters are not business rows


def test_faults_break_then_replay_matches(small):
    g, d = small
    r1 = pl.run_reference(d["arrivals"])
    assert len(r1["dlq"]) == 6 and len(r1["sequence_gaps"]) == 2
    assert rc.reconcile(r1, g["controls"])["overall"] in ("BREAK_EXPLAINED", "MATCH")
    r2 = pl.run_reference(d["arrivals"] + d["repairs"] + d["held_back"])
    assert rc.reconcile(r2, g["controls"])["overall"] == "MATCH"
    assert r2["dlq_resolved_by_replay"] == 6 and not r2["dlq"]
    assert rc.against_truth(r2, g["truth"], g["events"])["balance_wrong"] == 0


def test_arrival_order_is_not_commit_order(small):
    g, d = small
    naive = pl.run_reference(d["arrivals"] + d["repairs"] + d["held_back"], mode="naive")
    gov = pl.run_reference(d["arrivals"] + d["repairs"] + d["held_back"])
    assert rc.against_truth(gov, g["truth"])["balance_wrong"] == 0
    assert rc.against_truth(naive, g["truth"])["balance_wrong"] > 0


def test_unannounced_release_reconciles_but_is_wrong_unless_governed():
    g = ev.generate(600, 2400, release_cutover=0.6)
    naive = pl.run_reference(ev.deliver(g["events"])["arrivals"], mode="naive")
    assert rc.reconcile(naive, g["controls"])["overall"] == "MATCH"            # totals add up...
    assert quality.run(naive["silver"])["all_passed"]                         # ...rules pass...
    assert rc.against_truth(naive, g["truth"], g["events"])["rows_misread"] > 0  # ...and the meaning is wrong
    gov = pl.run_reference(ev.deliver(g["events"])["arrivals"], contract=ct.load("3.0.0"))
    assert gov["quarantine_from_seq"] is not None and gov["quarantine_from_seq"] <= g["cutover_seq"] + 1
    assert rc.against_truth(gov, g["truth"], g["events"])["rows_misread"] == 0
    assert rc.reconcile(gov, g["controls"])["overall"] == "BREAK_EXPLAINED"


def test_announced_release_with_both_contracts_is_clean():
    g = ev.generate(600, 2400, release_cutover=0.6, v4_header="CUSTREC-04")
    r = pl.run_reference(ev.deliver(g["events"])["arrivals"], contract=[ct.load("3.0.0"), ct.load("4.0.0")])
    assert rc.reconcile(r, g["controls"])["overall"] == "MATCH" and not r["dlq"]


def test_access_policy_has_no_violations_and_untagged_columns_are_hidden():
    g = ev.generate(100, 100)
    r = pl.run_reference(ev.deliver(g["events"])["arrivals"])
    res = governance.check(r["silver"], ct.tags(ct.load("3.0.0")))
    assert res["all_clear"]
    assert "surname" not in res["bi_dashboard"]["columns_visible"]
    assert not governance.view([{"mystery": 1}], {}, "collections_agent_tool")[0]


# ---------- lineage ----------
def test_openlineage_events_validate_and_bad_ones_fail():
    e = lineage.run_events("t", ct.load("3.0.0"), {"recon": "MATCH"}, "2026-11-30T23:59:59Z")
    assert lineage.validate(e) == []
    bad = copy.deepcopy(e); del bad[1]["run"]["runId"]
    assert lineage.validate(bad)


# ---------- features ----------
@pytest.fixture(scope="module")
def feats():
    return features.run(n=3000)


def test_feature_spec_is_5a_spec(feats):
    assert feats["spec_hash"] == cfeat.spec_hash() and feats["spec_version"] == cfeat.FEATURE_SPEC["version"]


def test_point_in_time_reproduces_5a_and_online_matches_offline(feats):
    assert feats["pit_vs_5A_table"]["rows_differing"] == 0
    assert feats["online_vs_offline_pit"]["rows_differing"] == 0
    assert feats["online_statement_window_vs_offline_pit"]["rows_differing"] > 0


def test_leaky_snapshot_inflates_validation_and_underperforms_at_serving(feats):
    s = feats["leakage_simulation"]
    assert s["latest_snapshot"]["validation_auc_as_reported"] > s["point_in_time"]["validation_auc_as_reported"]
    assert s["latest_snapshot"]["auc_on_serving_features"] < s["point_in_time"]["auc_on_serving_features"]


# ---------- corpus ----------
@pytest.fixture(scope="module")
def corp():
    return corpus.run()


def test_corpus_provenance_and_incremental_maintenance(corp):
    assert corp["reconcile_v1"]["clean"] and corp["reconcile_v2"]["clean"]
    assert corp["day_two"]["delete_docs"] == ["MOR-03", "PAY-02"]
    assert "LEN-04" in corp["day_two"]["metadata_docs"] and "LEN-04" not in corp["day_two"]["upsert_docs"]
    assert corp["day_two"]["held"][0]["doc_id"] == "OPE-05"


def test_naive_builder_and_manual_upload_are_caught(corp):
    n = corp["naive_append_only"]
    assert n["withdrawn_still_indexed"] > 0 and n["acl_mismatch"] > 0 and not n["clean"]
    assert corp["manual_upload_injected"]["orphans"] == 1
    assert corp["cut_off_times_cited"]["governed"] == ["3:30 PM"]
    assert "4:00 PM" in corp["cut_off_times_cited"]["naive"]


# ---------- static artefacts ----------
def test_static_artefacts_pinned_to_london_and_free_of_secrets():
    files = [p for p in GCP.rglob("*") if p.is_file() and ".terraform" not in p.parts and p.suffix != ".hcl"]
    assert len(files) >= 10
    text = "\n".join(p.read_text() for p in files)
    for bad in (r"AIza[0-9A-Za-z_\-]{30,}", r"-----BEGIN [A-Z ]*PRIVATE KEY", r"\"private_key\"", r"ya29\.", r"google_service_account_key"):
        assert not re.search(bad, text), bad
    regions = set(re.findall(r"\b(?:us|europe|asia|me|africa|australia|northamerica|southamerica)-[a-z]+\d\b", text))
    assert regions == {"europe-west2"}
    json.loads((GCP / "custrec_event.avsc").read_text())
