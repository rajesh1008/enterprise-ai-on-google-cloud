"""The deterministic baseline (Chapter 13): keyword rules before any model.

The point is not that rules are good. The point is that the agent must beat them on a
labeled set, by segment, at a price, before it earns a place in the flow.
"""
from __future__ import annotations
import re

PATTERNS = [
    ("lock", r"\b(do not (want any new credit|lend)|decline all|refuse any credit|frozen|self-exclusion|not from me)\b"),
    ("password", r"\b(password|security word)\b"),
    ("dispute", r"\b(dispute|disputing|default|late payments?|arrears|ccj|fraudulent|recorded twice|do not recognise|cleared the balance)\b"),
]


def classify(text: str) -> dict:
    t = text.lower()
    for label, pat in PATTERNS:
        m = re.search(pat, t)
        if m:
            return {"noc_type": label, "evidence_quote": m.group(0), "confidence": "high"}
    return {"noc_type": "unclear", "evidence_quote": "", "confidence": "low"}
