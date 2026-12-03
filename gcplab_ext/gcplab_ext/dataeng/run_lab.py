"""Chapter 3A lab: python -m gcplab_ext.dataeng.run_lab  (writes runs/ch03a_dataeng_lab.json)

Runs on a laptop CPU with Apache Beam's DirectRunner. Everything is synthetic; nothing calls Google Cloud.
"""
from __future__ import annotations
import json, pathlib, re, sys
import apache_beam
from . import (contract as ct, corpus, events as ev, features, governance, lineage, pipeline as pl,
               quality, reconcile as rc)

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "runs" / "ch03a_dataeng_lab.json"
LINEAGE_OUT = ROOT / "runs" / "ch03a_lineage_events.jsonl"
WORK = ROOT / "runs" / "ch03a_work"
EVENT_TIME = "2026-11-30T23:59:59Z"
N_ACCOUNTS, N_CHANGES = 2400, 7200


def summarise(run: dict, controls: dict, truth: dict, events: list[dict]) -> dict:
    r = rc.reconcile(run, controls)
    return {"arrivals": run["arrivals"], "silver_rows": len(run["silver"]), "dead_letters_open": len(run["dlq"]),
            "dead_letters_resolved_by_replay": run["dlq_resolved_by_replay"],
            "dead_letter_reasons": sorted({re.sub(r"'.*?'|\d{4}-\d\d-\d\d", "…", d["reason"]) for d in run["dlq"]}),
            "duplicates_dropped": run["duplicates_dropped"], "sequence_gaps": len(run["sequence_gaps"]),
            "canary_checks": len(run["canaries"]), "canary_mismatches": sum(1 for c in run["canaries"] if not c["match"]),
            "quarantine_from_seq": run["quarantine_from_seq"], "quarantined_rows": run["quarantined"],
            "reconciliation": r, "against_synthetic_truth": rc.against_truth(run, truth, events),
            "quality": quality.run(run["silver"])}


def beam_and_check(arrivals, **kw):
    b = pl.run_beam(arrivals, **kw)
    r = pl.run_reference(arrivals, **kw)
    same = all(b[k] == r[k] for k in r)
    return b, same


def main() -> int:
    c3, c31, c4 = ct.load("3.0.0"), ct.load("3.1.0"), ct.load("4.0.0")
    shipped = dict(c4, version="3.0.1", customProperties=[dict(p, value="CUSTREC-03") if p["property"] == "sourceHeader" else p
                                                          for p in c4["customProperties"]])
    out = {"lab": "ch03a-dataeng", "seed": ev.SEED, "apache_beam": apache_beam.__version__,
           "python": sys.version.split()[0], "accounts": N_ACCOUNTS, "changes": N_CHANGES,
           "contracts": {"schema_errors": {v: len(ct.schema_errors(c)) for v, c in (("3.0.0", c3), ("3.1.0", c31), ("4.0.0", c4))},
                         "3.0.0->3.1.0": ct.classify_change(c3, c31), "3.0.0->4.0.0": ct.classify_change(c3, c4),
                         "3.0.0->3.0.1 as shipped": ct.classify_change(c3, shipped)},
           "scenarios": {}, "beam_matches_reference": {}}
    lineage_events, runners = [], set()

    # S1: a clean day
    g = ev.generate(N_ACCOUNTS, N_CHANGES)
    d = ev.deliver(g["events"])
    WORK.mkdir(parents=True, exist_ok=True)
    b, same = beam_and_check(d["arrivals"], mode="governed", contract=c3)
    pl.run_beam(d["arrivals"], mode="governed", contract=c3, outdir=str(WORK))
    for f in WORK.glob("*.jsonl"):           # canonical order so reruns are byte-identical
        f.write_text("".join(sorted(f.read_text().splitlines(keepends=True))))
    runners.add(b["runner"])
    out["events_emitted"] = len(g["events"])
    out["scenarios"]["S1_clean_governed"] = summarise(b, g["controls"], g["truth"], g["events"])
    out["beam_matches_reference"]["S1"] = same
    out["access_governance"] = governance.check(b["silver"], ct.tags(c3))

    # S2: delivery faults (at-least-once duplicates, out-of-order, malformed records, events held back)
    d2 = ev.deliver(g["events"], dup_rate=0.03, shuffle_window=60, malformed=6, held_back=3)
    out["delivery_faults"] = {"duplicates_injected": d2["duplicates"], "malformed_injected": len(d2["repairs"]),
                              "held_back": len(d2["held_back"]), "shuffle_window_events": 60}
    nb, same_n = beam_and_check(d2["arrivals"], mode="naive")
    gb1, same1 = beam_and_check(d2["arrivals"], mode="governed", contract=c3)
    replay = d2["arrivals"] + d2["repairs"] + d2["held_back"]
    gb2, same2 = beam_and_check(replay, mode="governed", contract=c3)
    out["scenarios"]["S2_faults_naive"] = summarise(nb, g["controls"], g["truth"], g["events"])
    out["scenarios"]["S2_faults_governed_run1"] = summarise(gb1, g["controls"], g["truth"], g["events"])
    out["scenarios"]["S2_faults_governed_after_replay"] = summarise(gb2, g["controls"], g["truth"], g["events"])
    out["beam_matches_reference"].update({"S2_naive": same_n, "S2_run1": same1, "S2_replay": same2})

    # S3: the v4 status-code release, shipped mid-day under the unchanged CUSTREC-03 header
    g3 = ev.generate(N_ACCOUNTS, N_CHANGES, release_cutover=0.6)
    d3 = ev.deliver(g3["events"])
    nb3, s_n3 = beam_and_check(d3["arrivals"], mode="naive")
    gb3, s_g3 = beam_and_check(d3["arrivals"], mode="governed", contract=c3)
    g3b = ev.generate(N_ACCOUNTS, N_CHANGES, release_cutover=0.6, v4_header="CUSTREC-04")
    d3b = ev.deliver(g3b["events"])
    gb3b, s_g3b = beam_and_check(d3b["arrivals"], mode="governed", contract=[c3, c4])
    out["release_cutover_seq"] = g3["cutover_seq"]
    out["scenarios"]["S3_v4_unannounced_naive"] = summarise(nb3, g3["controls"], g3["truth"], g3["events"])
    out["scenarios"]["S3_v4_unannounced_governed"] = summarise(gb3, g3["controls"], g3["truth"], g3["events"])
    out["scenarios"]["S3_v4_announced_governed_v3_and_v4_contracts"] = summarise(gb3b, g3b["controls"], g3b["truth"], g3b["events"])
    out["beam_matches_reference"].update({"S3_naive": s_n3, "S3_governed": s_g3, "S3_announced": s_g3b})
    for r in (b, gb1, gb2, gb3, gb3b, nb, nb3):
        runners.add(r["runner"])

    for name, run, con in (("S1_clean", b, c3), ("S2_run1", gb1, c3), ("S2_replay", gb2, c3), ("S3_unannounced", gb3, c3),
                           ("S3_announced", gb3b, c4)):
        rec = rc.reconcile(run, (g3 if name == "S3_unannounced" else g3b if name == "S3_announced" else g)["controls"])
        lineage_events += lineage.run_events(name, con, {"silverRows": len(run["silver"]), "deadLetters": len(run["dlq"]),
                                                         "quarantined": run["quarantined"], "recon": rec["overall"]}, EVENT_TIME)
    out["lineage"] = {"events": len(lineage_events), "schema_errors": len(lineage.validate(lineage_events)),
                      "note": "OpenLineage 2-0-2 RunEvents with schema and column-lineage facets; kept in Halcyon's own store because the Data Lineage API retains lineage for 30 days and gives no column-level lineage for custom events."}
    LINEAGE_OUT.write_text("".join(json.dumps(e, sort_keys=True) + "\n" for e in lineage_events))
    out["beam_runner"] = sorted(runners)

    out["features"] = features.run()
    out["corpus"] = corpus.run()
    OUT.write_text(json.dumps(out, indent=2, sort_keys=False, default=str) + "\n")
    print(json.dumps({k: out[k] for k in ("beam_matches_reference", "beam_runner")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
