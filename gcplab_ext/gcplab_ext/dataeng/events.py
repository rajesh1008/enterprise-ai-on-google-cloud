"""Synthetic change-data-capture (CDC) events from HCB, with the faults real feeds have.

One business day (30 November 2026). The source emits a snapshot of every account and then the day's
changes, each with a contiguous commit sequence number. At the end of the day HCB produces control totals
(open accounts and balance by product), which is what the analytical store is reconciled against.

Faults are injected on the *delivery* side (duplicates, out-of-order arrival, events held back past the
reconciliation run, malformed records) and on the *producer* side (the v4 status-code release, emitted
under the unchanged v3 copybook header). All names, numbers and accounts are synthetic.
"""
from __future__ import annotations
import base64, datetime as dt, hashlib, random
from . import copybook as cb

SEED = 3101
BUSINESS_DATE = dt.date(2026, 11, 30)
PRODUCTS = ("personal_loan", "card", "overdraft")
SURNAMES = ("ADEBAYO", "BRENNAN", "CHAUDHRY", "DAVIES", "EVANS", "FRASER", "GALLAGHER", "HUGHES", "IQBAL",
            "JONES", "KHAN", "LLOYD", "MORGAN", "NOWAK", "OKAFOR", "PATEL", "QUINN", "ROBERTS", "SINGH",
            "THOMAS", "UDDIN", "VAUGHAN", "WILLIAMS", "YOUNG")
# Canary ("golden") accounts: test accounts in the live source whose true state the data layer knows.
GOLDEN = {"HALTEST00001": "active", "HALTEST00002": "dormant", "HALTEST00003": "deceased",
          "HALTEST00004": "frozen", "HALTEST00005": "dormant", "HALTEST00006": "deceased"}


def _eid(key: str, seq: int) -> str:
    return hashlib.sha256(f"HCB:{key}:{seq}".encode()).hexdigest()[:16]


def _ts(seq: int, total: int) -> str:
    sec = int(86399 * seq / max(total, 1))
    t = dt.datetime.combine(BUSINESS_DATE, dt.time()) + dt.timedelta(seconds=sec)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def product_of(acct: str) -> str:
    if acct.startswith("HALTEST"):
        return "test"
    h = int(hashlib.sha256(acct.encode()).hexdigest()[:6], 16) % 100
    return "personal_loan" if h < 40 else "card" if h < 75 else "overdraft"


def _initial(rng: random.Random, acct: str) -> dict:
    r = rng.random()
    status = "active" if r < 0.80 else "dormant" if r < 0.89 else "deceased" if r < 0.95 else "frozen"
    prod = product_of(acct)
    bal = (-rng.randint(50_000, 2_500_000) if prod == "personal_loan" else
           -rng.randint(0, 600_000) if prod == "card" else rng.randint(-250_000, 400_000))
    return {"account_ref": acct, "customer_id": f"C{rng.randint(0, 10**8 - 1):08d}", "surname": rng.choice(SURNAMES),
            "status": status, "months_in_arrears": rng.choice([0] * 8 + [1, 2, 3]), "balance_pence": bal,
            "last_updated": BUSINESS_DATE - dt.timedelta(days=rng.randint(1, 400)), "vulnerable": rng.random() < 0.08}


def generate(n_accounts: int = 2400, n_changes: int = 7200, release_cutover: float | None = None,
             v4_header: str = "CUSTREC-03", seed: int = SEED) -> dict:
    """Return the source's true event stream (in commit order), its final truth and its control totals.

    `release_cutover`, if set, is the fraction of the day after which HCB emits v4 status codes while the
    header still says CUSTREC-03 (the Chapter 28 failure, seen from the data side). Pass
    v4_header="CUSTREC-04" for the corrected release, which announces itself."""
    rng = random.Random(seed)
    accts = [f"{40000000 + i * 7:08d}HCB0"[:12] for i in range(n_accounts)]
    state = {a: _initial(rng, a) for a in accts}
    for g, st in GOLDEN.items():
        state[g] = {"account_ref": g, "customer_id": f"T{int(g[-5:]):08d}", "surname": "CANARY", "status": st,
                    "months_in_arrears": 0, "balance_pence": 100, "last_updated": BUSINESS_DATE - dt.timedelta(days=30),
                    "vulnerable": False}
    total = len(state) + n_changes
    cut = None if release_cutover is None else int(total * release_cutover)
    events, seq, closed, nxt = [], 0, set(), n_accounts

    def emit(op: str, key: str):
        nonlocal seq
        seq += 1
        release = "v4" if cut is not None and seq > cut else "v3"
        rec = None if op == "d" else base64.b64encode(cb.encode(state[key], release)).decode()
        events.append({"event_id": _eid(key, seq), "source": "HCB", "object": "CUSTREC", "op": op,
                       "commit_seq": seq, "commit_ts": _ts(seq, total), "key": key,
                       "copybook": v4_header if release == "v4" else "CUSTREC-03",
                       "record": rec, "_release": release,
                       "_true_status": None if op == "d" else state[key]["status"]})

    for a in list(state):
        emit("r", a)
    live = [a for a in accts]
    for k in range(n_changes):
        if k % 400 == 0:                                  # canary heartbeat: one golden account per 400 changes
            g = list(GOLDEN)[(k // 400) % len(GOLDEN)]
            state[g]["last_updated"] = BUSINESS_DATE
            emit("u", g)
            continue
        r = rng.random()
        if r < 0.006:                                     # new account
            a = f"{40000000 + nxt * 7:08d}HCB0"[:12]; nxt += 1
            state[a] = _initial(rng, a); state[a]["status"] = "active"; state[a]["last_updated"] = BUSINESS_DATE
            live.append(a); emit("c", a); continue
        a = rng.choice(live)
        s = state[a]
        if r < 0.011 and s["status"] != "deceased":     # closure
            live.remove(a); closed.add(a); emit("d", a); continue
        if r < 0.04:                                      # status change
            s["status"] = rng.choice([x for x in ("active", "dormant", "deceased", "frozen") if x != s["status"]])
        elif r < 0.12:                                    # arrears update
            s["months_in_arrears"] = rng.choice([0, 0, 1, 2, 3, 4])
        else:                                             # posting
            s["balance_pence"] += rng.randint(-40_000, 40_000)
        s["last_updated"] = BUSINESS_DATE
        emit("u", a)

    truth = {a: dict(state[a]) for a in state if a not in closed}
    controls = control_totals(truth)
    controls["max_commit_seq"] = seq
    return {"events": events, "truth": truth, "closed": sorted(closed), "controls": controls, "cutover_seq": cut}


def control_totals(states: dict) -> dict:
    """HCB's end-of-day control file: open (not closed) accounts and balance in pence, by product.
    Canary accounts are excluded by the source, as they would be from regulatory totals."""
    out = {p: {"accounts": 0, "balance_pence": 0} for p in PRODUCTS}
    for a, s in states.items():
        p = product_of(a)
        if p == "test":
            continue
        out[p]["accounts"] += 1
        out[p]["balance_pence"] += s["balance_pence"]
    return {"business_date": BUSINESS_DATE.isoformat(), "by_product": out}


def deliver(events: list[dict], *, dup_rate: float = 0.0, shuffle_window: int = 0, malformed: int = 0,
            held_back: int = 0, seed: int = SEED + 1) -> dict:
    """What the pipeline actually receives: at-least-once, possibly out of order, possibly corrupted.

    Returns arrivals for the first run, the events held back until after it, and the corrected records the
    source would resend for the malformed ones (same event_id, flagged as a replay)."""
    rng = random.Random(seed)
    evs = [dict(e) for e in events]
    repairs = []
    candidates = [i for i, e in enumerate(evs) if e["op"] == "u" and not e["key"].startswith("HALTEST")]
    mal_idx = sorted(rng.sample(candidates, malformed))
    for j, i in enumerate(mal_idx):
        good = dict(evs[i]); good["replay"] = True
        raw = bytearray(base64.b64decode(evs[i]["record"]))
        if j % 3 == 2:
            raw[54:59] = "26400".encode(cb.CP)               # day 400 of the year: invalid Julian date
        else:
            raw[53:54] = "*".encode(cb.CP)                   # overpunch sign byte destroyed
        evs[i]["record"] = base64.b64encode(bytes(raw)).decode()
        repairs.append(good)
    held_idx = set(rng.sample([i for i, e in enumerate(evs) if e["op"] == "u" and not e["key"].startswith("HALTEST")
                               and i not in mal_idx], held_back)) if held_back else set()
    held = [evs[i] for i in sorted(held_idx)]
    arrivals = [e for i, e in enumerate(evs) if i not in held_idx]
    dups = [dict(e) for e in arrivals if rng.random() < dup_rate]
    arrivals = arrivals + dups
    arrivals.sort(key=lambda e: e["commit_seq"])
    if shuffle_window:
        keyed = [(e["commit_seq"] + rng.uniform(0, shuffle_window), i, e) for i, e in enumerate(arrivals)]
        arrivals = [e for _, _, e in sorted(keyed)]
    return {"arrivals": arrivals, "held_back": held, "repairs": repairs, "duplicates": len(dups)}
