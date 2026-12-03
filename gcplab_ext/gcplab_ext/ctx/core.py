"""Shared primitives: deterministic randomness, token counting, spans, rendering, packets, intervals.

Token counts are an approximation: one token per word or punctuation mark (regex \\w+|[^\\w\\s]).
Gemini's tokenizer differs; the CountTokens arm in gcp/ctx/ is static and was not executed.
"""
from __future__ import annotations
import hashlib, math, re
from functools import lru_cache
from dataclasses import dataclass, field, replace

TODAY = "2026-11-30"
_TOK = re.compile(r"\w+|[^\w\s]")


def u(*keys) -> float:
    """Deterministic uniform [0,1) from the keys (no global RNG, no PYTHONHASHSEED dependence)."""
    h = hashlib.sha256("|".join(map(str, keys)).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2 ** 64


@lru_cache(maxsize=200000)
def ntok(text: str) -> int:
    return len(_TOK.findall(text))


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


AUTHORITY = {1: "platform instruction", 2: "bank policy", 3: "system of record", 4: "tool result",
             5: "agent memory", 6: "conversation", 7: "external content"}


@dataclass(frozen=True)
class Span:
    sid: str
    kind: str                 # instruction | policy | record | tool_result | memory | history | user | tool_def | filler
    text: str
    authority: int = 7
    slot: str | None = None   # the question key this span bears on
    value: str | None = None  # the claim it makes for that slot
    scope: str = "retail"     # business unit the claim applies to
    tenant: str | None = None # customer the span belongs to (None = not customer data)
    valid_from: str = "2020-01-01"
    valid_to: str | None = None
    recorded: str = "2020-01-01"
    source: str = ""
    trusted: bool = True      # False for external content and anything a customer or third party wrote
    injection: bool = False   # contains an instruction aimed at the model
    governing: bool = False   # may not be dropped or shortened by compression
    meta: tuple = field(default_factory=tuple)

    def with_(self, **kw):
        return replace(self, **kw)

    def current(self, today=TODAY) -> bool:
        return self.valid_from <= today and (self.valid_to is None or self.valid_to > today)


def header(s: Span) -> str:
    if s.kind == "tool_def":
        return f"[tool | {'current' if s.valid_to is None else 'deprecated ' + s.valid_to} | {s.source}]"
    bits = [s.sid, AUTHORITY[s.authority], f"authority {s.authority}", f"scope {s.scope}",
            f"valid {s.valid_from} to {s.valid_to or 'open'}", f"recorded {s.recorded}"]
    if s.source:
        bits.append(f"source {s.source} sha256:{sha(s.text)[:12]}")
    return "[" + " | ".join(bits) + "]"


def render(s: Span, labelled: bool, quarantine: bool = False) -> str:
    body = s.text
    if quarantine and not s.trusted:
        body = f"<untrusted-data>\n{body}\n</untrusted-data>"
    return (header(s) + "\n" + body) if labelled else body


@dataclass
class Packet:
    spans: list            # ordered Span list
    labelled: bool
    quarantine: bool = False
    dropped: list = field(default_factory=list)   # (sid, reason)

    def __post_init__(self):
        self.rendered = [render(s, self.labelled, self.quarantine) for s in self.spans]
        self.tok = [ntok(r) for r in self.rendered]
        self.total = sum(self.tok)

    def positions(self):
        """Relative midpoint (0..1) of every span in token order."""
        out, acc = [], 0
        for t in self.tok:
            out.append((acc + t / 2) / max(1, self.total)); acc += t
        return out

    def text(self) -> str:
        return "\n\n".join(self.rendered)

    def manifest(self) -> dict:
        return {"labelled": self.labelled, "quarantine": self.quarantine, "tokens": self.total,
                "packet_sha256": sha(self.text()),
                "included": [{"sid": s.sid, "source": s.source, "span_sha256": sha(s.text), "tokens": t,
                              "authority": s.authority, "tenant": s.tenant} for s, t in zip(self.spans, self.tok)],
                "dropped": [{"sid": a, "reason": b} for a, b in self.dropped]}


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def rate(k, n):
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "ci95": wilson(k, n)}
