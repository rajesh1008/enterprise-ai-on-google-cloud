"""E2. Two agents, one case: lost updates, optimistic concurrency, leases and fencing.

The collections agent adds a payment arrangement; the remediation agent records a
fee refund. Each reads the case document, decides, and writes it back. A seeded
scheduler interleaves their read and write phases.

  C1 blind overwrite         read, modify, write whole document (last writer wins)
  C1b blind field patch     write only the changed fields onto the current document
  C2 optimistic concurrency  write only if the version is unchanged; on conflict
                             re-read, re-check the business rule, retry
  C3 lease, no fencing       a 30-second lease; a paused holder may resume after
                             expiry and still write
  C4 lease with fencing      as C3, but every write carries the lease's monotonic
                             token and the store refuses a lower one
"""
from __future__ import annotations
import random
from .store import EventStore

AGENTS = ("collections", "remediation")


def _apply(body: dict, agent: str) -> dict:
    b = dict(body)
    if agent == "collections":
        # business rule: no arrangement may be set on arrears the bank has waived
        if not b.get("arrears_waived"):
            b["arrangement"] = "3x monthly"
    else:
        b["refund_pence"] = 2500
        b["arrears_waived"] = True
        b.pop("arrangement", None)          # a waiver supersedes any arrangement
    b.setdefault("touched_by", [])
    b["touched_by"] = sorted(set(b["touched_by"]) | {agent})
    return b


def _check(body: dict) -> dict:
    lost = len(body.get("touched_by", [])) < 2
    rule = bool(body.get("arrears_waived")) and "arrangement" in body
    return {"lost_update": lost, "rule_violation": rule}


def _patch(st, snap: dict, new: dict):
    """Write only the fields this agent changed, onto whatever is there now."""
    cur, _, _ = st.doc_get("case")
    merged = dict(cur)
    for k in set(snap) | set(new):
        if k == "touched_by":
            continue
        if snap.get(k) != new.get(k):
            if k in new:
                merged[k] = new[k]
            else:
                merged.pop(k, None)
    merged["touched_by"] = sorted(set(cur.get("touched_by", [])) | set(new.get("touched_by", [])))
    st.doc_put("case", merged)


def trial_c1_c2(rng: random.Random, optimistic: bool, patch: bool = False):
    st = EventStore()
    st.doc_put("case", {"case": "HAL-C-1"})
    order = list(AGENTS)
    rng.shuffle(order)
    overlap = rng.random() < 0.5            # both read before either writes
    retries = 0
    if overlap:
        snaps = {a: st.doc_get("case") for a in order}
        for a in order:
            body, v, _ = snaps[a]
            new = _apply(body, a)
            if patch:
                _patch(st, body, new)
            elif not optimistic:
                st.doc_put("case", new)
            else:
                while not st.doc_put("case", new, expected=v):
                    retries += 1
                    body, v, _ = st.doc_get("case")
                    new = _apply(body, a)
    else:
        for a in order:
            body, v, _ = st.doc_get("case")
            if patch:
                _patch(st, body, _apply(body, a))
            else:
                st.doc_put("case", _apply(body, a), expected=v if optimistic else None)
    res = _check(st.doc_get("case")[0])
    res["retries"] = retries
    res["overlap"] = overlap
    return res


def trial_lease(rng: random.Random, fencing: bool, ttl: float = 30.0):
    """Agent A takes the lease (token 1) and pauses for a seeded time; if the pause
    exceeds the TTL, agent B takes the lease (token 2), writes, and A then resumes
    and writes on the strength of its expired lease."""
    st = EventStore()
    st.doc_put("case", {"case": "HAL-C-1"})
    pause = rng.expovariate(1 / 12.0)        # mean 12 s; a GC pause, a slow model call
    a_body, _, _ = st.doc_get("case")
    a_new = _apply(a_body, "collections")
    stale = pause > ttl
    rejected = False
    if stale:
        b_body, _, _ = st.doc_get("case")
        st.doc_put("case", _apply(b_body, "remediation"), fence=2 if fencing else None)
        ok = st.doc_put("case", a_new, fence=1 if fencing else None)
        rejected = not ok
        if rejected:                         # A learns it lost the lease; re-reads and redoes
            body, _, _ = st.doc_get("case")
            st.doc_put("case", _apply(body, "collections"), fence=3)
    else:
        st.doc_put("case", a_new, fence=1 if fencing else None)
        b_body, _, _ = st.doc_get("case")
        st.doc_put("case", _apply(b_body, "remediation"), fence=2 if fencing else None)
    res = _check(st.doc_get("case")[0])
    res.update({"stale_holder": stale, "stale_write_rejected": rejected})
    return res


def run(n: int = 500, seed: int = 2702) -> dict:
    out = {}
    for name, fn in [("C1_blind_overwrite", lambda r: trial_c1_c2(r, False)),
                     ("C1b_blind_field_patch", lambda r: trial_c1_c2(r, False, patch=True)),
                     ("C2_optimistic_version", lambda r: trial_c1_c2(r, True)),
                     ("C3_lease_no_fencing", lambda r: trial_lease(r, False)),
                     ("C4_lease_with_fencing", lambda r: trial_lease(r, True))]:
        rng = random.Random(seed)
        agg = {"trials": n, "lost_update": 0, "rule_violation": 0, "retries": 0,
               "overlapping_or_stale": 0, "stale_write_rejected": 0}
        for _ in range(n):
            r = fn(rng)
            agg["lost_update"] += r["lost_update"]
            agg["rule_violation"] += r["rule_violation"]
            agg["retries"] += r.get("retries", 0)
            agg["overlapping_or_stale"] += r.get("overlap", False) or r.get("stale_holder", False)
            agg["stale_write_rejected"] += r.get("stale_write_rejected", False)
        out[name] = agg
    return {"n": n, "seed": seed, "lease_ttl_s": 30.0, "pause_mean_s": 12.0, "designs": out}
