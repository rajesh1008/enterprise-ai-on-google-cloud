"""E8. A long-running remediation as a durable, replayed workflow.

The workflow is ordinary Python written as a generator that yields commands
(activity, timer-bounded wait for a signal, version marker). The engine keeps a
history; after a crash it re-runs the generator from the start and feeds it the
recorded results (replay), so the code resumes exactly where it was. This is
the model behind durable-execution engines; it is implemented here in about a
hundred lines so its two sharp edges can be measured:

  1. Activities are at-least-once. A crash after an activity's effect and before
     its completion is recorded runs it again. Only an idempotency key on the
     effect makes that harmless.
  2. Replay requires determinism. Changing the code of a workflow that is in
     flight breaks replay unless the change is gated by a version marker.

Time is simulated: the approval wait (five days, then a reminder and a second
five days, then escalation to a team leader) costs nothing while it waits.
"""
from __future__ import annotations
import random
from .systems import System, Crash

DAY = 86400.0


class NonDeterminism(Exception):
    pass


class Waiting(Exception):
    pass


class Ctx:
    def __init__(self, engine, wf):
        self.engine, self.wf = engine, wf

    def activity(self, name, **kw):
        return ("activity", name, kw)

    def wait_signal(self, name, timeout):
        return ("signal", name, {"timeout": timeout})

    def patched(self, marker):
        return ("patch", marker, {})


def remediation_v1(ctx, case):
    yield ctx.activity("open_plan")
    yield ctx.activity("hold_collections")
    yield ctx.activity("submit_cra")
    decision = yield ctx.wait_signal("approval", timeout=5 * DAY)
    if decision is None:
        yield ctx.activity("remind_and_escalate")
        decision = yield ctx.wait_signal("approval", timeout=5 * DAY)
    if decision != "approved":
        yield ctx.activity("withdraw_cra")
        yield ctx.activity("release_hold")
        yield ctx.activity("cancel_plan")
        return "compensated"
    yield ctx.activity("send_letter")
    yield ctx.activity("refund_fee")
    yield ctx.activity("close_case")
    return "completed"


def remediation_v2_unsafe(ctx, case):
    """v2 adds an affordability check before the CRA submission, with no marker."""
    yield ctx.activity("open_plan")
    yield ctx.activity("hold_collections")
    yield ctx.activity("affordability_check")
    yield ctx.activity("submit_cra")
    decision = yield ctx.wait_signal("approval", timeout=5 * DAY)
    if decision is None:
        yield ctx.activity("remind_and_escalate")
        decision = yield ctx.wait_signal("approval", timeout=5 * DAY)
    if decision != "approved":
        yield ctx.activity("withdraw_cra")
        yield ctx.activity("release_hold")
        yield ctx.activity("cancel_plan")
        return "compensated"
    yield ctx.activity("send_letter")
    yield ctx.activity("refund_fee")
    yield ctx.activity("close_case")
    return "completed"


def remediation_v2_patched(ctx, case):
    """The same change behind a version marker: old histories take the old path."""
    yield ctx.activity("open_plan")
    yield ctx.activity("hold_collections")
    if (yield ctx.patched("affordability-2026-12")):
        yield ctx.activity("affordability_check")
    yield ctx.activity("submit_cra")
    decision = yield ctx.wait_signal("approval", timeout=5 * DAY)
    if decision is None:
        yield ctx.activity("remind_and_escalate")
        decision = yield ctx.wait_signal("approval", timeout=5 * DAY)
    if decision != "approved":
        yield ctx.activity("withdraw_cra")
        yield ctx.activity("release_hold")
        yield ctx.activity("cancel_plan")
        return "compensated"
    yield ctx.activity("send_letter")
    yield ctx.activity("refund_fee")
    yield ctx.activity("close_case")
    return "completed"


class Engine:
    def __init__(self, idempotent_effects: bool, crash_rng: random.Random, p_crash: float):
        self.sys = System("all_systems", idempotent=idempotent_effects)
        self.histories = {}          # wf -> list of events
        self.signals = {}            # wf -> list of (time, name, value)
        self.started = {}
        self.wait_start = {}         # (wf, command index) -> time the wait began
        self.crash_rng, self.p_crash = crash_rng, p_crash
        self.replays = self.activity_executions = self.activity_reexecutions = 0
        self.crashes = 0

    def start(self, wf, now):
        self.histories[wf] = []
        self.started[wf] = now

    def run(self, wf, code, now):
        """Run (or replay) the workflow up to the next wait. Returns result or None."""
        hist = self.histories[wf]
        replaying_upto = len(hist)
        if replaying_upto:
            self.replays += 1
        gen = code(Ctx(self, wf), wf)
        i = 0
        send = None
        try:
            while True:
                cmd = gen.send(send)
                kind, name, kw = cmd
                if i < len(hist):
                    ev = hist[i]
                    if kind == "patch" and not (ev[0] == "patch" and ev[1] == name):
                        send = False                    # an old history: take the old path
                        continue                        # a marker absent from history consumes no slot
                    if (ev[0], ev[1]) != (kind, name):
                        raise NonDeterminism(f"{wf}: history has {ev[0]}:{ev[1]} at {i}, code asks {kind}:{name}")
                    send = ev[2]
                    i += 1
                    continue
                if kind == "patch":
                    hist.append(("patch", name, True))
                    send = True
                    i += 1
                elif kind == "activity":
                    key = f"{wf}:{i}:{name}"
                    already = any(e["op"] == name and e["ref"] == wf for e in self.sys.effects)
                    self.sys.call(name, key=key, ref=wf, mode="ok")
                    self.activity_executions += 1
                    if already:
                        self.activity_reexecutions += 1
                    if self.crash_rng.random() < self.p_crash:
                        self.crashes += 1
                        raise Crash(name)           # effect done, completion not recorded
                    hist.append(("activity", name, "ok"))
                    send = "ok"
                    i += 1
                elif kind == "signal":
                    waited_from = self.wait_start.setdefault((wf, i), now)
                    got = [x for x in self.signals.get(wf, []) if x[1] == name and waited_from <= x[0] <= now
                           and x[0] <= waited_from + kw["timeout"]]
                    if got:
                        hist.append(("signal", name, got[0][2]))
                        self.signals[wf].remove(got[0])
                        send = got[0][2]
                        i += 1
                    elif now >= waited_from + kw["timeout"]:
                        hist.append(("signal", name, None))   # timed out
                        send = None
                        i += 1
                    else:
                        raise Waiting()
        except StopIteration as stop:
            return stop.value


def simulate(n=200, seed=2708, idempotent=True, p_crash=0.10, p_no_reply_first=0.25,
             p_no_reply_ever=0.05, p_reject=0.10):
    rng = random.Random(seed)
    eng = Engine(idempotent, random.Random(seed + 1), p_crash)
    plans = {}
    for k in range(n):
        wf = f"HAL-REM-{k:04d}"
        u = rng.random()
        if u < p_no_reply_ever:
            reply = None
        elif u < p_no_reply_ever + p_no_reply_first:
            reply = 5 * DAY + rng.uniform(0.5, 4.5) * DAY          # after the reminder
        else:
            reply = rng.uniform(0.1, 4.5) * DAY
        decision = "rejected" if rng.random() < p_reject else "approved"
        plans[wf] = (reply, decision)
        eng.start(wf, 0.0)
        if reply is not None:
            eng.signals.setdefault(wf, []).append((reply, "approval", decision))
    results = {}
    for t in [0.0] + [d * DAY for d in range(1, 12)]:
        for wf in sorted(plans):
            if wf in results:
                continue
            for _attempt in range(20):
                try:
                    r = eng.run(wf, remediation_v1, t)
                    results[wf] = r
                    break
                except Crash:
                    continue                    # the worker restarts and replays
                except Waiting:
                    break
    effects_by = {}
    for e in eng.sys.effects:
        effects_by[(e["ref"], e["op"])] = effects_by.get((e["ref"], e["op"]), 0) + 1
    dups = sum(1 for v in effects_by.values() if v > 1)
    return {"workflows": n, "completed": sum(1 for r in results.values() if r == "completed"),
            "compensated": sum(1 for r in results.values() if r == "compensated"),
            "unfinished": n - len(results),
            "escalated_after_first_timeout": sum(1 for h in eng.histories.values()
                                                 if any(e[1] == "remind_and_escalate" for e in h)),
            "crashes": eng.crashes, "replays": eng.replays, "activity_executions": eng.activity_executions,
            "activity_reexecutions": eng.activity_reexecutions, "duplicate_effects": dups}


def versioning(n=60, seed=2709):
    """Start n workflows on v1; let them reach the approval wait; deploy v2;
    deliver approvals and replay every workflow on the new code."""
    out = {}
    for label, code in [("v2_without_marker", remediation_v2_unsafe), ("v2_with_marker", remediation_v2_patched)]:
        eng = Engine(True, random.Random(seed), 0.0)
        for k in range(n):
            wf = f"HAL-REM-V{k:03d}"
            eng.start(wf, 0.0)
            try:
                eng.run(wf, remediation_v1, 0.0)
            except Waiting:
                pass
            eng.signals.setdefault(wf, []).append((1 * DAY, "approval", "approved"))
        errors = completed = 0
        for k in range(n):
            wf = f"HAL-REM-V{k:03d}"
            try:
                r = eng.run(wf, code, 2 * DAY)
                completed += r == "completed"
            except NonDeterminism:
                errors += 1
        # new workflows started after the deploy take the new path
        fresh = 0
        for k in range(10):
            wf = f"HAL-REM-N{k:03d}"
            eng.start(wf, 2 * DAY)
            eng.signals.setdefault(wf, []).append((2.5 * DAY, "approval", "approved"))
            try:
                eng.run(wf, code, 2 * DAY)
            except Waiting:
                pass
            r = eng.run(wf, code, 3 * DAY)
            fresh += any(e[1] == "affordability_check" for e in eng.histories[wf]) and r == "completed"
        out[label] = {"in_flight": n, "nondeterminism_errors": errors, "in_flight_completed": completed,
                      "new_workflows_with_new_step": fresh}
    return out


def run():
    return {"keyed_effects": simulate(idempotent=True), "unkeyed_effects": simulate(idempotent=False),
            "versioning": versioning()}
