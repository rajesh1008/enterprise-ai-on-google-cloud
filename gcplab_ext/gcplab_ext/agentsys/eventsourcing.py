"""E5. Event sourcing: rebuilding state, reading it as it was, and binding an
approval to the version the approver saw.

Case streams mix schema v1 events (amount as a display string, '£25.00') and v2
events (integer pence). An upcaster converts v1 on read. Each approval records
the stream version the approver was shown. In some cases a worker amends the
refund after the approval; replaying the stream to the approved version reveals it.
"""
from __future__ import annotations
import random
from .store import EventStore


def _upcast_refund_v1(d: dict):
    s = d["amount"].replace("£", "").replace(",", "")
    pounds, _, pence = s.partition(".")
    return "RefundProposed", 2, {"amount_pence": int(pounds) * 100 + int((pence + "00")[:2])}


UPCASTERS = {("RefundProposed", 1): _upcast_refund_v1}


def project(events: list[dict]) -> dict:
    st = {"refund_pence": None, "approved_version": None, "approved": False, "events": 0}
    for e in events:
        st["events"] += 1
        if e["type"] == "RefundProposed":
            st["refund_pence"] = e["data"]["amount_pence"]
        elif e["type"] == "Approved":
            st["approved"] = True
            st["approved_version"] = e["data"]["seen_version"]
    return st


def run(n: int = 300, seed: int = 2705, p_v1=0.4, p_amend_after_approval=0.05) -> dict:
    rng = random.Random(seed)
    store = EventStore()
    live = {}
    amended = 0
    for i in range(n):
        s = f"case-HAL-C-{i:04d}"
        pence = rng.choice([1200, 2500, 3500, 4800, 12000, 25000])
        if rng.random() < p_v1:
            store.append(s, 0, [("RefundProposed", {"amount": f"£{pence // 100}.{pence % 100:02d}"})], schema=1)
        else:
            store.append(s, 0, [("RefundProposed", {"amount_pence": pence})], schema=2)
        v = store.version(s)
        store.append(s, v, [("Approved", {"seen_version": v, "by": "reviewer"})], schema=2)
        live[s] = {"refund_pence": pence}
        if rng.random() < p_amend_after_approval:
            amended += 1
            newp = pence * 2
            store.append(s, store.version(s), [("RefundProposed", {"amount_pence": newp})], schema=2)
            live[s] = {"refund_pence": newp}
    mismatches = 0
    stale = 0
    for s in store.streams("case-"):
        full = project(store.read(s, upcasters=UPCASTERS))
        if full["refund_pence"] != live[s]["refund_pence"]:
            mismatches += 1
        at_approval = project(store.read(s, upto_version=full["approved_version"], upcasters=UPCASTERS))
        if at_approval["refund_pence"] != full["refund_pence"]:
            stale += 1
    return {"n": n, "seed": seed, "v1_events_upcast": sum(1 for s in store.streams("case-")
                                                         for e in store.read(s) if e["schema"] == 1),
            "replay_vs_live_mismatches": mismatches, "amended_after_approval_injected": amended,
            "stale_approvals_detected_by_replay": stale,
            "events": store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]}
