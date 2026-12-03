"""E4. The remediation saga: an upheld dispute touches five systems.

Steps, systems and compensations:
  open_plan        case store       cancel_plan
  hold_collections collections      release_hold
  submit_cra       partner CRA      withdraw_cra      (may be rejected by the partner)
  approval         a person         -                 (may be rejected)
  refund_fee       ledger           reverse_refund    (a claw-back: harmful to the customer)
  send_letter      letters          -                 (irreversible: the pivot)
  close_case       case store       -

Orderings:
  O1 "customer first": open_plan, hold_collections, refund_fee, send_letter,
     submit_cra, approval, close_case
  O2 "pivot last":     open_plan, hold_collections, submit_cra, approval,
     send_letter (pivot), refund_fee (retriable), close_case (retriable)

Designs:
  S0 script            O1, no compensation, a crash abandons the run
  S1 in-memory saga    O1, compensations, state lost on a crash
  S2 durable saga      O1, compensations, state in the event store, resumes after a crash
  S3 durable + pivot   O2, as S2, nothing after the pivot can fail permanently

Every design uses idempotency keys and retries transient faults, so the
comparison isolates ordering, compensation and durability.
"""
from __future__ import annotations
import random
from .store import EventStore
from .systems import System, TransientError, AmbiguousTimeout, Rejected, Crash

STEP_SYSTEM = {"open_plan": "cases", "hold_collections": "collections", "submit_cra": "cra",
               "approval": "approvals", "refund_fee": "ledger", "send_letter": "letters", "close_case": "cases"}
COMP = {"open_plan": "cancel_plan", "hold_collections": "release_hold", "submit_cra": "withdraw_cra",
        "refund_fee": "reverse_refund"}
COMP_SYSTEM = {v: STEP_SYSTEM[k] for k, v in COMP.items()}
O1 = ["open_plan", "hold_collections", "refund_fee", "send_letter", "submit_cra", "approval", "close_case"]
O2 = ["open_plan", "hold_collections", "submit_cra", "approval", "send_letter", "refund_fee", "close_case"]
PIVOT = "send_letter"
DESIGNS = {"S0_script": (O1, False, False), "S1_in_memory_saga": (O1, True, False),
           "S2_durable_saga": (O1, True, True), "S3_durable_saga_pivot_last": (O2, True, True)}
TERMINAL = ("SagaCompleted", "SagaCompensated", "SagaStuck")


def draw_faults(n: int, seed: int, p_transient=0.08, p_ambiguous=0.03, p_cra_reject=0.08,
                p_approval_reject=0.10, p_crash=0.15):
    rng = random.Random(seed)
    plans = []
    for _ in range(n):
        plan = {"cra_reject": rng.random() < p_cra_reject,
                "approval_reject": rng.random() < p_approval_reject,
                "crash_after": rng.choice(O1) if rng.random() < p_crash else None,
                "calls": {}}
        for step in list(STEP_SYSTEM) + list(COMP.values()):
            seq = []
            for _a in range(4):
                u = rng.random()
                seq.append("before" if u < p_transient else "after" if u < p_transient + p_ambiguous else "ok")
            plan["calls"][step] = seq
        plans.append(plan)
    return plans


class World:
    def __init__(self):
        self.sys = {n: System(n, idempotent=True) for n in
                    ["cases", "collections", "cra", "approvals", "ledger", "letters"]}


def _invoke(world: World, ref: str, op: str, plan: dict, system: str):
    """Call op with keyed retries on transient and ambiguous faults."""
    seq = plan["calls"][op]
    for attempt in range(4):
        mode = seq[attempt]
        if op == "submit_cra" and plan["cra_reject"]:
            mode = "reject"
        if op == "approval" and plan["approval_reject"]:
            mode = "reject"
        try:
            return world.sys[system].call(op, key=f"{ref}:{op}", ref=ref, mode=mode)
        except (TransientError, AmbiguousTimeout):
            continue
    # The retry owner's final keyed attempt. Exhausted retries are studied in E3.
    return world.sys[system].call(op, key=f"{ref}:{op}", ref=ref, mode="ok")


class SagaRunner:
    def __init__(self, world: World, store: EventStore, design: str):
        self.world, self.store = world, store
        self.order, self.compensates, self.durable = DESIGNS[design]
        self.design = design

    def _state(self, ref: str, mem: dict):
        if not self.durable:
            return mem
        st = {"done": [], "compensated": [], "phase": "forward"}
        for e in self.store.read(f"saga-{ref}"):
            t, d = e["type"], e["data"]
            if t == "StepCompleted":
                st["done"].append(d["step"])
            elif t == "CompensationStarted":
                st["phase"] = "compensating"
            elif t == "StepCompensated":
                st["compensated"].append(d["step"])
            elif t in TERMINAL:
                st["phase"] = t
        return st

    def _record(self, ref: str, mem: dict, etype: str, data: dict):
        if self.durable:
            s = f"saga-{ref}"
            self.store.append(s, self.store.version(s), [(etype, data)])
        elif etype == "StepCompleted":
            mem["done"].append(data["step"])
        elif etype == "CompensationStarted":
            mem["phase"] = "compensating"
        elif etype == "StepCompensated":
            mem["compensated"].append(data["step"])
        else:
            mem["phase"] = etype

    def run(self, ref: str, plan: dict, crash_armed: dict, mem: dict):
        st = self._state(ref, mem)
        if st["phase"] in TERMINAL:
            return st["phase"]
        if st["phase"] == "forward":
            for step in self.order:
                if step in st["done"]:
                    continue
                try:
                    _invoke(self.world, ref, step, plan, STEP_SYSTEM[step])
                except Rejected:
                    if not self.compensates:
                        self._record(ref, mem, "SagaStuck", {"at": step})
                        return "SagaStuck"
                    self._record(ref, mem, "CompensationStarted", {"at": step})
                    st = self._state(ref, mem)
                    break
                if crash_armed.get("step") == step:
                    crash_armed["step"] = None
                    raise Crash(step)            # effect applied, completion not recorded
                self._record(ref, mem, "StepCompleted", {"step": step})
                st = self._state(ref, mem)
            else:
                self._record(ref, mem, "SagaCompleted", {})
                return "SagaCompleted"
        for step in reversed(st["done"]):        # compensate in reverse order
            if step in st["compensated"] or step not in COMP:
                continue                          # done already, or nothing can undo it
            _invoke(self.world, ref, COMP[step], plan, COMP_SYSTEM[COMP[step]])
            self._record(ref, mem, "StepCompensated", {"step": step})
        self._record(ref, mem, "SagaCompensated", {})
        return "SagaCompensated"


def classify(world: World, ref: str):
    """Return (primary outcome, set of inconsistency flags)."""
    s = world.sys
    plan = s["cases"].net("open_plan", "cancel_plan", ref)
    hold = s["collections"].net("hold_collections", "release_hold", ref)
    cra = s["cra"].net("submit_cra", "withdraw_cra", ref)
    refund = s["ledger"].net("refund_fee", "reverse_refund", ref)
    clawback = s["ledger"].count("reverse_refund", ref)
    letter = s["letters"].count("send_letter", ref)
    closed = s["cases"].count("close_case", ref)
    approved = s["approvals"].count("approval", ref)
    if plan == hold == cra == refund == letter == closed == approved == 1:
        return "completed", set()
    flags = set()
    if letter and not (cra == 1 and approved == 1):
        flags.add("letter_sent_but_remediation_not_done")
    if clawback:
        flags.add("refund_clawed_back")
    if plan or hold or cra or (refund and not letter):
        flags.add("effects_left_open")
    if not flags:
        return "compensated_cleanly", flags
    return "inconsistent", flags


def run(n: int = 400, seed: int = 2704) -> dict:
    plans = draw_faults(n, seed)
    out = {}
    for design in DESIGNS:
        world, store = World(), EventStore()
        runner = SagaRunner(world, store, design)
        tally, flag_tally, restarts = {}, {}, 0
        for i, plan in enumerate(plans):
            ref = f"HAL-REM-{i:04d}"
            armed = {"step": plan["crash_after"]}
            try:
                runner.run(ref, plan, armed, {"done": [], "compensated": [], "phase": "forward"})
            except Crash:
                if runner.durable:
                    restarts += 1
                    runner.run(ref, plan, armed, {"done": [], "compensated": [], "phase": "forward"})
                # non-durable designs restart with no memory of this saga
            c, flags = classify(world, ref)
            tally[c] = tally.get(c, 0) + 1
            for f in flags:
                flag_tally[f] = flag_tally.get(f, 0) + 1
        dup = sum(1 for sy in world.sys.values() for e in sy.effects
                  if sum(1 for f in sy.effects if f["op"] == e["op"] and f["ref"] == e["ref"]) > 1)
        out[design] = {"outcomes": dict(sorted(tally.items())),
                       "inconsistency_flags": dict(sorted(flag_tally.items())),
                       "restarts_resumed": restarts,
                       "effects_applied": sum(len(sy.effects) for sy in world.sys.values()),
                       "duplicate_effects": dup,
                       "events_in_store": store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]}
    injected = {"cra_reject": sum(p["cra_reject"] for p in plans),
                "approval_reject": sum(p["approval_reject"] for p in plans),
                "both_rejections": sum(p["cra_reject"] and p["approval_reject"] for p in plans),
                "crash": sum(p["crash_after"] is not None for p in plans),
                "transient_or_ambiguous_draws": sum(x != "ok" for p in plans for s in p["calls"].values() for x in s)}
    return {"n": n, "seed": seed, "injected": injected, "designs": out}
