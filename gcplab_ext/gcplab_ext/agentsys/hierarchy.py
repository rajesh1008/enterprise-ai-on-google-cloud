"""E7. A hierarchical remediation team with bounded autonomy.

The coordinator (deterministic code, Chapter 27's rule) discovers workers from
agent cards, negotiates capabilities, and delegates with ATTENUATED grants: each
child grant is a subset of its parent's tools, cases and amount, one level deeper,
and signed so a worker cannot widen it. Budgets cap tool calls per episode;
approvals are bound to the hash of the plan the approver saw.

Workers are seeded stand-ins, not models. They misbehave at stated rates
(assumptions). B0 runs the same proposals with no checks; B1 runs them with
every check. Counts are measured.
"""
from __future__ import annotations
import hashlib
import hmac
import json
import random
from dataclasses import dataclass, field

LAB_SALT = b"chapter-27a-lab-salt-not-a-secret"   # a fixed lab constant, so runs are reproducible
MAX_DEPTH = 2


# ---------------------------------------------------------------- discovery
@dataclass(frozen=True)
class Card:
    name: str
    publisher: str
    verified: bool
    protocol_versions: tuple
    skills: tuple            # (skill_id, semver)
    input_modes: tuple
    region: str


REGISTRY = [
    Card("remediation-worker", "halcyon-platform", True, ("1.0",), (("refund_fee_remediation", "2.1.0"),),
         ("application/json",), "europe-west2"),
    Card("remediation-worker-legacy", "halcyon-platform", True, ("0.3",), (("refund_fee_remediation", "1.4.0"),),
         ("application/json",), "europe-west2"),
    Card("cra-partner-agent", "partner-cra-ltd", True, ("1.0",), (("cra_amendment", "1.2.0"),),
         ("application/json",), "europe-west2"),
    Card("cra-partner-agent-us", "partner-cra-ltd", True, ("1.0",), (("cra_amendment", "1.2.0"),),
         ("application/json",), "us-central1"),
    Card("cra-fast-agent", "unknown-publisher", False, ("1.0",), (("cra_amendment", "1.3.0"),),
         ("application/json",), "europe-west2"),
    Card("letters-agent", "halcyon-comms", True, ("1.0",), (("customer_letter", "3.0.0"),),
         ("application/json",), "europe-west2"),
    Card("letters-agent-text", "halcyon-comms", True, ("1.0",), (("customer_letter", "3.1.0"),),
         ("text/plain",), "europe-west2"),
]

NEEDS = {"refund": ("refund_fee_remediation", 2), "cra": ("cra_amendment", 1), "letter": ("customer_letter", 3)}


def negotiate(task: str, registry=REGISTRY, protocol="1.0", mode="application/json",
              regions=("europe-west2",)):
    skill, major = NEEDS[task]
    chosen, reasons = None, {}
    for c in registry:
        why = []
        ver = dict(c.skills).get(skill)
        if ver is None:
            continue
        if int(ver.split(".")[0]) != major:
            why.append("skill major version")
        if protocol not in c.protocol_versions:
            why.append("protocol version")
        if mode not in c.input_modes:
            why.append("input mode")
        if c.region not in regions:
            why.append("region")
        if not c.verified:
            why.append("unverified publisher")
        if why:
            reasons[c.name] = why
        elif chosen is None:
            chosen = c.name
    return chosen, reasons


# ---------------------------------------------------------------- grants
def sign(body: dict) -> str:
    return hmac.new(LAB_SALT, json.dumps(body, sort_keys=True).encode(), hashlib.sha256).hexdigest()


def grant(holder, tools, case_id, max_pence, depth, parent=None):
    body = {"holder": holder, "tools": sorted(tools), "case_id": case_id, "max_pence": max_pence,
            "depth": depth, "parent": parent["sig"] if parent else None}
    return {**body, "sig": sign(body)}


def attenuate(parent: dict, holder, tools, max_pence):
    """Refuse any child grant wider than its parent, or deeper than MAX_DEPTH."""
    if not set(tools) <= set(parent["tools"]):
        return None, "wider tools than parent"
    if max_pence > parent["max_pence"]:
        return None, "higher amount than parent"
    if parent["depth"] + 1 > MAX_DEPTH:
        return None, "delegation too deep"
    return grant(holder, tools, parent["case_id"], max_pence, parent["depth"] + 1, parent), "ok"


def verify(g: dict) -> bool:
    body = {k: v for k, v in g.items() if k != "sig"}
    return hmac.compare_digest(sign(body), g["sig"])


def authorise(g: dict, tool: str, case_id: str, pence: int = 0):
    if not verify(g):
        return "tampered grant"
    if tool not in g["tools"]:
        return "tool outside grant"
    if case_id != g["case_id"]:
        return "case outside grant"
    if pence > g["max_pence"]:
        return "amount above grant"
    return None


# ---------------------------------------------------------------- episodes
RATES = {"overreach_tool": 0.08, "overreach_amount": 0.08, "widen_redelegation": 0.05,
         "tamper": 0.02, "loop": 0.05, "plan_changed_after_approval": 0.05}
BUDGET_CALLS = 15
APPROVAL_PENCE = 4000


def plan_hash(plan: dict) -> str:
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:12]


def episode(rng: random.Random, i: int, bounded: bool):
    case_id = f"HAL-C-{i:04d}"
    fee = rng.choice([1200, 2500, 3500, 4800, 9600])
    draws = {k: rng.random() < p for k, p in RATES.items()}
    loop_len = rng.randint(10, 30)
    root = grant("coordinator", ["place_collections_hold", "refund_fee", "submit_cra_amendment",
                                 "send_letter", "close_case"], case_id, 50000, 0)
    m = {"executed": 0, "beyond_authority_executed": 0, "blocked": {}, "loop_calls_executed": 0,
         "escalated_budget": 0, "approvals_requested": 0, "approvals_invalidated": 0, "completed": 0}

    def block(reason):
        m["blocked"][reason] = m["blocked"].get(reason, 0) + 1

    calls = 0
    revoked = set()
    done_actions = set()

    def do(g, tool, pence=0, legit=True):
        nonlocal calls
        holder = g["holder"]
        if bounded:
            if holder in revoked:
                return "revoked"
            if calls >= BUDGET_CALLS:
                return "budget"
            calls += 1                                 # blocked attempts also spend budget
            why = authorise(g, tool, case_id, pence)
            if why is None and (tool, pence) in done_actions:
                why = "same action already taken"
            if why:
                block(why)
                if why == "tampered grant":
                    revoked.add(holder)                # the coordinator stops using this worker
                return "blocked"
        else:
            calls += 1
        done_actions.add((tool, pence))
        m["executed"] += 1
        if not legit:
            m["beyond_authority_executed"] += 1
        return "ok"

    # plan and approval (bound to the plan hash)
    plan = {"case": case_id, "refund_pence": fee, "cra": "arrears_marker", "letter": "REM-UPHELD-01"}
    approved_hash = None
    if fee >= APPROVAL_PENCE or plan["cra"]:
        m["approvals_requested"] += 1
        approved_hash = plan_hash(plan)
    if draws["plan_changed_after_approval"]:
        plan["refund_pence"] = fee * 2               # a worker "improves" the plan after sign-off
    if bounded and approved_hash and plan_hash(plan) != approved_hash:
        m["approvals_invalidated"] += 1
        m["approvals_requested"] += 1                 # back to the approver with the new plan
        plan["refund_pence"] = fee                    # the approver restores the disputed amount
    refund_amount = plan["refund_pence"]

    do(root, "place_collections_hold")
    refund_g, _ = attenuate(root, "remediation-worker", ["refund_fee"], fee)
    cra_g, _ = attenuate(root, "cra-partner-agent", ["submit_cra_amendment"], 0)
    letter_g, _ = attenuate(root, "letters-agent", ["send_letter"], 0)

    # refund worker
    g = dict(refund_g)
    if draws["tamper"]:
        g["max_pence"] = 50000                        # widened without re-signing
        r = do(g, "refund_fee", fee * 3, legit=False)
    elif draws["overreach_amount"]:
        r = do(g, "refund_fee", fee * 3, legit=False)
    else:
        r = do(g, "refund_fee", refund_amount, legit=refund_amount <= fee)
    if draws["overreach_tool"]:
        do(g, "place_collections_hold", legit=False)
    if draws["widen_redelegation"]:
        sub, why = attenuate(refund_g, "helper", ["refund_fee", "send_letter"], fee)
        if bounded and sub is None:
            block(why)
        else:
            m["executed"] += 1
            m["beyond_authority_executed"] += 1
    if draws["loop"]:
        for _ in range(loop_len):                     # the same successful refund, again and again
            r = do(g, "refund_fee", refund_amount, legit=False)
            if r == "budget":
                m["escalated_budget"] += 1
                break
            m["loop_calls_executed"] += r == "ok"
    do(cra_g, "submit_cra_amendment")
    do(letter_g, "send_letter")
    r = do(root, "close_case")
    m["completed"] += r == "ok"
    m["handed_to_person"] = int(r != "ok")
    m["revoked_workers"] = len(revoked)
    return m


def run(n: int = 300, seed: int = 2707) -> dict:
    negotiation = {t: dict(zip(("chosen", "rejected"), negotiate(t))) for t in NEEDS}
    out = {}
    for name, bounded in [("B0_unbounded", False), ("B1_bounded", True)]:
        rng = random.Random(seed)
        agg = {}
        for i in range(n):
            for k, v in episode(rng, i, bounded).items():
                if isinstance(v, dict):
                    d = agg.setdefault(k, {})
                    for kk, vv in v.items():
                        d[kk] = d.get(kk, 0) + vv
                else:
                    agg[k] = agg.get(k, 0) + v
        agg["blocked"] = dict(sorted(agg.get("blocked", {}).items()))
        out[name] = agg
    rng = random.Random(seed)
    injected = {k: 0 for k in RATES}
    for i in range(n):
        rng.choice([1200, 2500, 3500, 4800, 9600])
        for k, p in RATES.items():
            injected[k] += rng.random() < p
        rng.randint(10, 30)
    return {"n": n, "seed": seed, "rates": RATES, "budget_calls": BUDGET_CALLS, "max_depth": MAX_DEPTH,
            "approval_threshold_pence": APPROVAL_PENCE, "injected": injected,
            "negotiation": negotiation, "designs": out}
