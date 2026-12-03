"""Relationship-level access control. The filter is applied before traversal, retrieval and ranking, so a caller's
answer is computed from the subgraph it may see and nothing else (Chapter 23's rule, applied to edges)."""
from __future__ import annotations

ROLES = {
    "relationship_manager": {"edges": ("registry", "customer"), "docs": ("registry", "customer"), "dob": "month_year"},
    "kyc_analyst": {"edges": ("registry", "customer"), "docs": ("registry", "customer"), "dob": "full"},
    "fincrime_investigator": {"edges": ("registry", "customer", "investigation"),
                              "docs": ("registry", "customer", "investigation"), "dob": "full"},
    "mlro": {"edges": ("registry", "customer", "investigation"),
             "docs": ("registry", "customer", "investigation"), "dob": "full"},
}
GROUP = {"fincrime_investigator": "grp-fincrime-kyc-only", "mlro": "grp-fincrime-kyc-only"}


def edges_visible(role: str) -> tuple:
    return ROLES[role]["edges"]


def docs_visible(role: str, docs: list[dict]) -> list[dict]:
    ok = ROLES[role]["docs"]
    return [d for d in docs if d["sensitivity"] in ok]


def person_view(role: str, props: dict) -> dict:
    out = {k: v for k, v in props.items() if k in ("name", "dob", "dob_my", "unresolved")}
    if ROLES[role]["dob"] == "month_year":
        out.pop("dob", None)
    return out
