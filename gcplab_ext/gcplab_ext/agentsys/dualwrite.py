"""E1. The dual write: recording a decision and telling another system about it.

Four designs, the same seeded crash schedule for each:
  D1 write-then-publish   commit the case event, then publish (crash between -> lost)
  D2 publish-then-write   publish, then commit (crash or conflict between -> phantom)
  D3 outbox               event and outbox row in one transaction; a relay publishes
                          and marks; consumer is not idempotent
  D4 outbox + idempotent  as D3; consumer keeps an inbox and passes the message id
                          as the ledger's idempotency key
"""
from __future__ import annotations
import random
from .store import EventStore, ConcurrencyError
from .broker import Broker
from .systems import System

DESIGNS = ["D1_write_then_publish", "D2_publish_then_write", "D3_outbox", "D4_outbox_idempotent_consumer"]


def schedule(n: int, seed: int, p_app: float, p_conflict: float, p_relay: float, p_consumer: float):
    rng = random.Random(seed)
    return [{"app_crash": rng.random() < p_app, "conflict": rng.random() < p_conflict,
             "relay_crash": rng.random() < p_relay, "consumer_crash": rng.random() < p_consumer}
            for _ in range(n)]


def run_design(design: str, sched: list[dict]) -> dict:
    store, broker = EventStore(), Broker()
    ledger = System("ledger", idempotent=design.startswith("D4"))
    relay_crashes = {i for i, s in enumerate(sched) if s["relay_crash"]}
    consumer_crashes = {i for i, s in enumerate(sched) if s["consumer_crash"]}
    crashes = {"app": 0, "relay": 0, "consumer": 0}

    for i, s in enumerate(sched):
        d = f"HAL-DSP-{i:04d}"
        evt = [("DisputeUpheld", {"dispute": d, "refund_pence": 2500})]
        msg = (f"msg-{d}", "remediation", {"dispute": d, "refund_pence": 2500})
        if design.startswith("D1"):
            store.append(d, 0, evt)
            if s["app_crash"]:
                crashes["app"] += 1
                continue
            broker.publish(msg[1], msg[2], msg[0])
        elif design.startswith("D2"):
            broker.publish(msg[1], msg[2], msg[0])
            if s["app_crash"]:
                crashes["app"] += 1
                continue
            if s["conflict"]:                       # another writer got there first
                store.append(d, 0, [("NoteAdded", {"by": "collections-agent"})])
            try:
                store.append(d, 0, evt)
            except ConcurrencyError:
                continue
        else:
            if s["conflict"]:
                store.append(d, 0, [("NoteAdded", {"by": "collections-agent"})])
                v = store.version(d)                 # re-read and retry the command
                store.append(d, v, evt, outbox=[msg])
            else:
                store.append(d, 0, evt, outbox=[msg])

    # relay (D3, D4): publish, then mark; a crash between re-publishes on restart
    if design[:2] in ("D3", "D4"):
        while True:
            rows = store.pending()
            if not rows:
                break
            for row_id, msg_id, topic, payload in rows:
                import json
                broker.publish(topic, json.loads(payload), msg_id)
                idx = int(msg_id.rsplit("-", 1)[1])
                if idx in relay_crashes:
                    relay_crashes.discard(idx)      # crash once, then the relay restarts
                    crashes["relay"] += 1
                    break
                store.mark_published(row_id)

    # consumer: refund, then ack; a crash between leaves the message outstanding
    while True:
        m = broker.pull()
        if m is None:
            if broker.outstanding:
                broker.expire()
                continue
            break
        d = m["payload"]["dispute"]
        idx = int(d.rsplit("-", 1)[1])
        if design.startswith("D4"):
            if store.seen("refund-worker", m["msg_id"]):
                broker.ack(m)
                continue
            ledger.call("refund", key=m["msg_id"], ref=d, payload={"pence": 2500}, mode="ok")
        else:
            ledger.call("refund", key=f"{m['broker_id']}", ref=d, payload={"pence": 2500}, mode="ok")
        if idx in consumer_crashes:
            consumer_crashes.discard(idx)
            crashes["consumer"] += 1
            continue                                  # no ack: redelivered after the deadline
        if design.startswith("D4"):
            store.remember("refund-worker", m["msg_id"])
        broker.ack(m)

    out = {"correct": 0, "lost": 0, "phantom": 0, "duplicate": 0, "failed_cleanly": 0}
    for i in range(len(sched)):
        d = f"HAL-DSP-{i:04d}"
        recorded = any(e["type"] == "DisputeUpheld" for e in store.read(d))
        n = ledger.count("refund", d)
        if recorded and n == 1:
            out["correct"] += 1
        elif recorded and n == 0:
            out["lost"] += 1
        elif recorded and n > 1:
            out["duplicate"] += 1
        elif not recorded and n >= 1:
            out["phantom"] += 1
        else:
            out["failed_cleanly"] += 1
    out["crashes_injected"] = crashes
    out["publications"] = broker.published
    out["deliveries"] = broker.deliveries
    out["ledger_effects"] = len(ledger.effects)
    return out


def run(n: int = 400, seed: int = 2701, p_app=0.05, p_conflict=0.04, p_relay=0.05, p_consumer=0.05) -> dict:
    sched = schedule(n, seed, p_app, p_conflict, p_relay, p_consumer)
    return {"n": n, "seed": seed,
            "parameters": {"p_app_crash": p_app, "p_conflict": p_conflict, "p_relay_crash": p_relay,
                           "p_consumer_crash": p_consumer},
            "designs": {d: run_design(d, sched) for d in DESIGNS}}
