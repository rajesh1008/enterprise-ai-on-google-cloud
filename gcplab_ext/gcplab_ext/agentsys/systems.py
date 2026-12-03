"""Simulated systems of record for the upheld-dispute remediation flow.

Every system records each applied effect, so invariants can be checked after a
run. Faults are drawn from a seeded random.Random, so runs are reproducible.

Fault modes for one call:
  'ok'      - the effect is applied and the response returns.
  'before'  - the call fails before any effect (TransientError).
  'after'   - the effect is applied but the response is lost (AmbiguousTimeout).
  'reject'  - a permanent business rejection (Rejected), no effect.
"""
from __future__ import annotations
import random
from dataclasses import dataclass, field


class TransientError(Exception):
    pass


class AmbiguousTimeout(Exception):
    """The caller cannot tell whether the effect happened."""


class Rejected(Exception):
    pass


class Crash(Exception):
    """A process crash injected by the harness."""


@dataclass
class FaultProfile:
    p_before: float = 0.0
    p_after: float = 0.0
    p_reject: float = 0.0

    def draw(self, rng: random.Random) -> str:
        u = rng.random()
        if u < self.p_reject:
            return "reject"
        u -= self.p_reject
        if u < self.p_before:
            return "before"
        u -= self.p_before
        if u < self.p_after:
            return "after"
        return "ok"


@dataclass
class System:
    """A system of record. If `idempotent`, a repeated key returns the first result
    without a second effect. `lookup(ref)` is the reconciliation query a bank's
    system usually offers even when it does not honour idempotency keys."""
    name: str
    idempotent: bool = True
    faults: FaultProfile = field(default_factory=FaultProfile)
    rng: random.Random = field(default_factory=lambda: random.Random(0))
    effects: list = field(default_factory=list)
    by_key: dict = field(default_factory=dict)
    calls: int = 0
    lookups: int = 0

    def call(self, op: str, key: str, ref: str, payload: dict | None = None, mode: str | None = None):
        self.calls += 1
        mode = mode or self.faults.draw(self.rng)
        if mode == "reject":
            raise Rejected(f"{self.name}.{op} rejected {ref}")
        if mode == "before":
            raise TransientError(f"{self.name}.{op} unavailable")
        if self.idempotent and key in self.by_key:
            result = self.by_key[key]
        else:
            result = {"op": op, "ref": ref, "seq": len(self.effects) + 1, **(payload or {})}
            self.effects.append(result)
            if self.idempotent:
                self.by_key[key] = result
        if mode == "after":
            raise AmbiguousTimeout(f"{self.name}.{op} timed out after the effect")
        return result

    def lookup(self, op: str, ref: str):
        self.lookups += 1
        return [e for e in self.effects if e["op"] == op and e["ref"] == ref]

    def count(self, op: str, ref: str | None = None) -> int:
        return sum(1 for e in self.effects if e["op"] == op and (ref is None or e["ref"] == ref))

    def net(self, op: str, undo: str, ref: str) -> int:
        """Effects of `op` minus effects of its compensating `undo` for one ref."""
        return self.count(op, ref) - self.count(undo, ref)
