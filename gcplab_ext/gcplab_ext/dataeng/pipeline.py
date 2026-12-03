"""The governed pipeline: CDC events -> bronze (as received) -> silver (current state) -> gold (by product).

`run_beam` is an Apache Beam pipeline, executed in the lab with the DirectRunner. The same transforms
would run on Dataflow with a Pub/Sub source and BigQuery sinks (see gcp/dataeng/, static). `run_reference`
is a plain-Python implementation of the same logic, used by the tests to check the Beam output.

Two modes:
  governed  the contract is applied, failures go to a dead-letter table, golden (canary) accounts are
            checked, and everything after the last good canary is quarantined when a canary disagrees;
            current state is chosen by source commit sequence, not arrival order.
  naive     what the first version of the Halcyon extract did: decode with v3 semantics, default an
            unknown status code to "active", ignore the header, last arrival wins.
"""
from __future__ import annotations
import base64, json, logging
import apache_beam as beam
from . import contract as ct, copybook as cb
from .events import GOLDEN, BUSINESS_DATE, product_of

INF = 10 ** 12
_SINK: dict = {}




class CollectDoFn(beam.DoFn):
    """Module-level so Beam pickles it by reference and appends reach this process's _SINK
    (the DirectRunner runs in memory, in this process)."""
    def __init__(self, run_id, name):
        self.run_id, self.name = run_id, name

    def process(self, x):
        _SINK[self.run_id].setdefault(self.name, []).append(x)


# ---------------- per-event logic shared by Beam and the reference ----------------
def naive_decode(event: dict) -> tuple[str, dict]:
    base = {"event_id": event["event_id"], "key": event["key"], "commit_seq": event["commit_seq"], "op": event["op"]}
    if event["op"] == "d":
        return "ok", {**base, "deleted": True}
    try:
        f = cb.split(base64.b64decode(event["record"]))
        bal = cb.unoverpunch(f["BAL"])
        upd = cb.from_julian(f["LAST_UPD"])
    except cb.DecodeError as e:          # the naive job crashed on these; here it at least logs and skips
        return "dlq", {**base, "reason": f"structural: {e}"}
    return "ok", {**base, "deleted": False, "account_ref": f["ACCT_NO"].strip(), "customer_id": f["CUST_ID"].strip(),
                  "surname": f["SURNAME"].strip(), "status_code": f["STATUS"],
                  "status": cb.STATUS_V3.get(f["STATUS"], "active"), "in_arrears": f["ARR_IND"] == "Y",
                  "balance_pence": bal, "last_updated": upd.isoformat(), "vulnerable": f["VULN"] == "V"}


def decode(event: dict, mode: str, contract) -> tuple[str, dict]:
    """`contract` is one contract or a list; the one whose sourceHeader matches the event is applied."""
    if mode == "naive":
        return naive_decode(event)
    cs = contract if isinstance(contract, list) else [contract]
    chosen = next((c for c in cs if ct.custom(c, "sourceHeader") == event["copybook"]), cs[0])
    return ct.apply(event, chosen, BUSINESS_DATE)


def canary_result(row: dict) -> dict:
    return {"key": row["key"], "commit_seq": row["commit_seq"], "expected": GOLDEN[row["key"]],
            "observed": row.get("status"), "match": row.get("status") == GOLDEN[row["key"]]}


def quarantine_from(canaries: list[dict]) -> int:
    """Commit sequence from which rows are quarantined. For each canary that failed (wrong value or
    rejected), take the point just after the last time that same canary was read correctly; quarantine
    from the earliest such point. A canary that keeps matching says nothing about the codes it does not
    carry, which is why the bound is per canary. INF if every canary matched."""
    starts = []
    for key in {c["key"] for c in canaries if not c["match"]}:
        mine = [c for c in canaries if c["key"] == key]
        first_bad = min(c["commit_seq"] for c in mine if not c["match"])
        good = [c["commit_seq"] for c in mine if c["match"] and c["commit_seq"] < first_bad]
        starts.append(max(good) + 1 if good else 1)
    return min(starts) if starts else INF


def latest(rows: list[dict], ordering: str) -> dict:
    k = (lambda r: r["_arrival"]) if ordering == "arrival" else (lambda r: r["commit_seq"])
    return max(rows, key=k)


def gold(silver: list[dict]) -> dict:
    out = {}
    for r in silver:
        p = product_of(r["account_ref"])
        o = out.setdefault(p, {"accounts": 0, "balance_pence": 0})
        o["accounts"] += 1; o["balance_pence"] += r["balance_pence"]
    return dict(sorted(out.items()))


def _clean(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_")}


def _silver(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_") and k not in ("key", "op", "deleted")}


def canary_rejected(d: dict) -> dict:
    return {"key": d["key"], "commit_seq": d["commit_seq"], "expected": GOLDEN[d["key"]], "observed": "rejected", "match": False}


def _finish(ok_rows, dlq, canaries, mode, ordering, received_seqs, n_arrivals):
    q_from = quarantine_from(canaries) if mode == "governed" else INF
    business = [r for r in ok_rows if not r["key"].startswith("HALTEST")]
    # dedupe by event id (at-least-once delivery), keeping the first arrival
    seen, deduped = set(), []
    for r in sorted(business, key=lambda r: (r["event_id"], r["_arrival"])):
        if r["event_id"] in seen:
            continue
        seen.add(r["event_id"]); deduped.append(r)
    quarantined = [r for r in deduped if r["commit_seq"] >= q_from]
    usable = [r for r in deduped if r["commit_seq"] < q_from]
    by_key: dict[str, list] = {}
    for r in usable:
        by_key.setdefault(r["key"], []).append(r)
    silver = []
    for k, rs in by_key.items():
        last = latest(rs, ordering)
        if not last["deleted"]:
            silver.append(_silver(last))
    silver.sort(key=lambda r: r["account_ref"])
    mx = max(received_seqs) if received_seqs else 0
    gaps = sorted(set(range(1, mx + 1)) - set(received_seqs))
    ok_ids = {r["event_id"] for r in ok_rows}
    return {"silver": silver, "gold": gold(silver),
            "dlq": sorted((_clean(d) for d in dlq if d["event_id"] not in ok_ids), key=lambda d: (d["commit_seq"], d["event_id"])),
            "dlq_resolved_by_replay": len({d["event_id"] for d in dlq if d["event_id"] in ok_ids}),
            "canaries": sorted(canaries, key=lambda c: c["commit_seq"]),
            "quarantine_from_seq": None if q_from == INF else q_from, "quarantined": len(quarantined),
            "duplicates_dropped": len(business) - len(deduped), "sequence_gaps": gaps, "arrivals": n_arrivals,
            "max_seq_received": mx}


def _index(arrivals):
    return [dict(e, _arrival=i) for i, e in enumerate(arrivals)]


def run_reference(arrivals: list[dict], mode: str = "governed", contract: dict | None = None,
                  ordering: str | None = None) -> dict:
    contract = contract or ct.load("3.0.0")
    ordering = ordering or ("arrival" if mode == "naive" else "commit_seq")
    ok_rows, dlq, canaries = [], [], []
    for e in _index(arrivals):
        tag, r = decode(e, mode, contract)
        r["_arrival"] = e["_arrival"]
        if tag == "dlq":
            dlq.append(r)
            if r["key"].startswith("HALTEST"):
                canaries.append(canary_rejected(r))
            continue
        if r["key"].startswith("HALTEST") and not r.get("deleted"):
            canaries.append(canary_result(r))
        ok_rows.append(r)
    seqs = sorted({e["commit_seq"] for e in arrivals})
    return _finish(ok_rows, dlq, canaries, mode, ordering, seqs, len(arrivals))


# ---------------- Apache Beam ----------------
def run_beam(arrivals: list[dict], mode: str = "governed", contract: dict | None = None,
             ordering: str | None = None, outdir: str | None = None) -> dict:
    """Run the pipeline on Beam's DirectRunner and return the same structure as run_reference."""
    from apache_beam.options.pipeline_options import PipelineOptions
    contract = contract or ct.load("3.0.0")
    ordering = ordering or ("arrival" if mode == "naive" else "commit_seq")
    import uuid
    run_id = uuid.uuid4().hex
    _SINK[run_id] = results = {}

    class Decode(beam.DoFn):
        def process(self, e):
            tag, r = decode(e, mode, contract)
            r["_arrival"] = e["_arrival"]
            if tag == "dlq":
                yield beam.pvalue.TaggedOutput("dlq", r)
                if r["key"].startswith("HALTEST"):
                    yield beam.pvalue.TaggedOutput("canary", canary_rejected(r))
                return
            if r["key"].startswith("HALTEST"):
                if not r.get("deleted"):
                    yield beam.pvalue.TaggedOutput("canary", canary_result(r))
                return
            yield r

    def pick(kv, q_from):
        _, rows = kv
        rows = [r for r in rows if r["commit_seq"] < q_from]
        if not rows:
            return []
        last = latest(rows, ordering)
        return [] if last["deleted"] else [_silver(last)]

    def qfrom(canaries):
        return quarantine_from(canaries) if mode == "governed" else INF

    class _H(logging.Handler):
        def emit(self, rec):
            m = rec.getMessage()
            if "Running pipeline with PrismRunner" in m:
                results["_runner"] = "PrismRunner (selected by DirectRunner)"
            elif "falling back to DirectRunner" in m:
                results["_runner"] = "DirectRunner (fallback from Prism)"
    lg = logging.getLogger("apache_beam.runners.direct.direct_runner")
    hd = _H(); lg.addHandler(hd)
    prev = (lg.level, lg.propagate)
    lg.setLevel(logging.INFO); lg.propagate = False
    opts = PipelineOptions(flags=[], runner="DirectRunner", direct_num_workers=1, direct_running_mode="in_memory")
    with beam.Pipeline(options=opts) as p:
        ev = p | "Arrivals" >> beam.Create(_index(arrivals))
        dec = ev | "ApplyContract" >> beam.ParDo(Decode()).with_outputs("dlq", "canary", main="ok")
        canaries = dec.canary | "CanariesToList" >> beam.combiners.ToList()
        q = canaries | "QuarantineFrom" >> beam.Map(qfrom)
        ok_ids = dec.ok | "OkIds" >> beam.Map(lambda r: r["event_id"])
        first = (dec.ok | "KeyByEventId" >> beam.Map(lambda r: (r["event_id"], r))
                 | "GroupEventId" >> beam.GroupByKey()
                 | "Dedupe" >> beam.Map(lambda kv: (len(kv[1]) - 1, min(kv[1], key=lambda r: r["_arrival"]))))
        dups_total = first | "DupCounts" >> beam.Map(lambda t: t[0]) | "SumDups" >> beam.CombineGlobally(sum)
        rows = first | "Rows" >> beam.Map(lambda t: t[1])
        quarantined = (rows | "Q" >> beam.Filter(lambda r, qf: r["commit_seq"] >= qf, qf=beam.pvalue.AsSingleton(q))
                       | "CountQ" >> beam.combiners.Count.Globally())
        silver = (rows | "KeyByAccount" >> beam.Map(lambda r: (r["key"], r))
                  | "GroupAccount" >> beam.GroupByKey()
                  | "LatestState" >> beam.FlatMap(pick, q_from=beam.pvalue.AsSingleton(q)))
        gold_p = (silver | "KeyByProduct" >> beam.Map(lambda r: (product_of(r["account_ref"]), (1, r["balance_pence"])))
                  | "SumByProduct" >> beam.CombinePerKey(lambda xs: tuple(map(sum, zip(*xs))) if xs else (0, 0)))
        seqs = ev | "Seq" >> beam.Map(lambda e: e["commit_seq"]) | "DistinctSeq" >> beam.Distinct()

        def sink(name):
            return beam.ParDo(CollectDoFn(run_id, name))
        silver | "CollectSilver" >> sink("silver")
        gold_p | "CollectGold" >> sink("gold")
        dec.dlq | "CollectDLQ" >> sink("dlq")
        ok_ids | "CollectOkIds" >> sink("ok_ids")
        dec.canary | "CollectCanary" >> sink("canaries")
        seqs | "CollectSeq" >> sink("seqs")
        q | "CollectQ" >> sink("q")
        quarantined | "CollectQN" >> sink("qn")
        dups_total | "CollectDups" >> sink("dups")
        if outdir:
            from apache_beam.io import WriteToText
            silver | "SilverJSON" >> beam.Map(lambda r: json.dumps(r, sort_keys=True)) | "WriteSilver" >> WriteToText(
                f"{outdir}/silver_hcb_account_state", file_name_suffix=".jsonl", num_shards=1, shard_name_template="")
            dec.dlq | "DLQJSON" >> beam.Map(lambda r: json.dumps(_clean(r), sort_keys=True)) | "WriteDLQ" >> WriteToText(
                f"{outdir}/dlq_hcb_account_state", file_name_suffix=".jsonl", num_shards=1, shard_name_template="")

    lg.removeHandler(hd); lg.setLevel(prev[0]); lg.propagate = prev[1]
    del _SINK[run_id]
    silver_rows = sorted(results.get("silver", []), key=lambda r: r["account_ref"])
    seqs = sorted(results.get("seqs", []))
    q_from = results["q"][0]
    mx = max(seqs) if seqs else 0
    okset = set(results.get("ok_ids", []))
    dl = results.get("dlq", [])
    return {"silver": silver_rows,
            "gold": {k: {"accounts": v[0], "balance_pence": v[1]} for k, v in sorted(results.get("gold", []))},
            "dlq": sorted((_clean(d) for d in dl if d["event_id"] not in okset), key=lambda d: (d["commit_seq"], d["event_id"])),
            "dlq_resolved_by_replay": len({d["event_id"] for d in dl if d["event_id"] in okset}),
            "canaries": sorted(results.get("canaries", []), key=lambda c: c["commit_seq"]),
            "quarantine_from_seq": None if q_from == INF else q_from, "quarantined": results["qn"][0],
            "duplicates_dropped": results["dups"][0], "sequence_gaps": sorted(set(range(1, mx + 1)) - set(seqs)),
            "arrivals": len(arrivals), "max_seq_received": mx,
            "runner": results.get("_runner", "DirectRunner (Python, in-process)")}
