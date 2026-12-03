"""E3. Retry boundaries: ambiguous timeouts, layered retries and retry budgets.

Part A, ambiguous timeouts. A refund call fails before the effect (transient) or
after it (response lost). Strategies:
  R1 blind retry, non-idempotent ledger
  R2 retry with an idempotency key, idempotent ledger
  R3 reconcile, then retry: non-idempotent ledger, look the reference up before
     every retry that follows an ambiguous timeout
  R4 no retry after an ambiguous timeout: hand to a person

Part B, layered retries. Client SDK, gateway and workflow each retry; during an
outage every attempt fails. Policies:
  L1 every layer retries (3 x 3 x 5)
  L2 one retry owner: only the workflow retries (5); inner layers fail fast
  L3 L2 plus a retry budget: retries may not exceed 10% of first attempts in a window
"""
from __future__ import annotations
import random
from .systems import System, FaultProfile, TransientError, AmbiguousTimeout


def part_a(n: int = 1000, seed: int = 2703, p_before: float = 0.06, p_after: float = 0.04, max_attempts: int = 5):
    out = {}
    for strat in ["R1_blind_retry", "R2_idempotency_key", "R3_reconcile_then_retry", "R4_escalate_on_ambiguity"]:
        rng = random.Random(seed)
        ledger = System("ledger", idempotent=strat.startswith("R2"),
                        faults=FaultProfile(p_before=p_before, p_after=p_after), rng=rng)
        escalated = gave_up = 0
        for i in range(n):
            ref = f"HAL-DSP-{i:04d}"
            key = f"refund:{ref}"
            ambiguous = False
            done = False
            for attempt in range(max_attempts):
                if ambiguous and strat.startswith("R3"):
                    if ledger.lookup("refund", ref):
                        done = True
                        break
                if ambiguous and strat.startswith("R4"):
                    escalated += 1
                    done = True
                    break
                try:
                    ledger.call("refund", key=key if strat.startswith("R2") else f"{key}#{attempt}", ref=ref,
                                payload={"pence": 2500})
                    done = True
                    break
                except TransientError:
                    ambiguous = False
                except AmbiguousTimeout:
                    ambiguous = True
            if not done:
                gave_up += 1
        dup = sum(1 for i in range(n) if ledger.count("refund", f"HAL-DSP-{i:04d}") > 1)
        missing = sum(1 for i in range(n) if ledger.count("refund", f"HAL-DSP-{i:04d}") == 0)
        out[strat] = {"requests": n, "duplicate_refunds": dup, "missing_refunds": missing,
                      "escalated_to_person": escalated, "gave_up": gave_up,
                      "ledger_calls": ledger.calls, "reconciliation_lookups": ledger.lookups}
    return {"seed": seed, "p_before": p_before, "p_after": p_after, "max_attempts": max_attempts,
            "strategies": out}


def part_b(requests: int = 200, outage_from: int = 50, outage_to: int = 150, budget_ratio: float = 0.10,
           window: int = 20):
    """Requests arrive one per tick; the ledger is down between two ticks."""
    layers = {"L1_every_layer_retries": (3, 3, 5), "L2_single_retry_owner": (1, 1, 5),
              "L3_single_owner_plus_budget": (1, 1, 5)}
    out = {}
    for name, (c, g, w) in layers.items():
        attempts_total = 0
        attempts_in_outage = 0
        failed = 0
        firsts = []
        retries_window = []
        for t in range(requests):
            down = outage_from <= t < outage_to
            success = False
            for wi in range(w):
                if wi > 0 and name.startswith("L3"):
                    recent_first = sum(1 for x in firsts if x > t - window)
                    recent_retry = sum(1 for x in retries_window if x > t - window)
                    if recent_retry >= max(1, int(budget_ratio * recent_first)):
                        break
                    retries_window.append(t)
                if wi == 0:
                    firsts.append(t)
                for gi in range(g):
                    for ci in range(c):
                        attempts_total += 1
                        if down:
                            attempts_in_outage += 1
                        else:
                            success = True
                            break
                    if success:
                        break
                if success:
                    break
            failed += not success
        out[name] = {"attempt_multiplier_worst_case": c * g * w, "downstream_attempts": attempts_total,
                     "attempts_during_outage": attempts_in_outage, "requests_failed": failed}
    return {"requests": requests, "outage_ticks": [outage_from, outage_to], "budget_ratio": budget_ratio,
            "window_ticks": window, "policies": out}


def run():
    return {"ambiguous_timeouts": part_a(), "layered_retries": part_b()}
