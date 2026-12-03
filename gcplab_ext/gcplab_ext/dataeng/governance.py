"""Column-level access governance from the contract's policy tags.

The contract tags each column (hcb.pii.direct, hcb.pii.indirect, hcb.financial, hcb.special.vulnerability,
hcb.internal). Each reader role is granted fine-grained read on some tags and a masking rule on others,
as BigQuery column-level security and dynamic data masking would apply them (gcp/dataeng/, static). The
lab applies the same policy to local rows and checks that no role sees a column it should not.
"""
from __future__ import annotations
import hashlib

# role -> {tag: "clear" | "sha256" | "nullify"}; a tag absent from the map is denied (column dropped)
POLICY = {
    "credit_risk_analyst": {"hcb.internal": "clear", "hcb.financial": "clear", "hcb.pii.indirect": "sha256",
                            "hcb.pii.direct": "nullify"},
    "collections_agent_tool": {"hcb.internal": "clear", "hcb.financial": "clear", "hcb.pii.indirect": "clear",
                               "hcb.pii.direct": "clear", "hcb.special.vulnerability": "clear"},
    "bi_dashboard": {"hcb.internal": "clear", "hcb.financial": "clear"},
}
NEVER_CLEAR = {"bi_dashboard": {"hcb.pii.direct", "hcb.pii.indirect", "hcb.special.vulnerability"},
               "credit_risk_analyst": {"hcb.pii.direct", "hcb.special.vulnerability"}}


def view(rows: list[dict], tags: dict, role: str) -> list[dict]:
    pol = POLICY[role]
    out = []
    for r in rows:
        v = {}
        for col, val in r.items():
            tag = tags.get(col)                     # a column with no tag in the contract is not visible
            rule = pol.get(tag) if tag else None
            if rule is None:
                continue
            v[col] = val if rule == "clear" else None if rule == "nullify" else hashlib.sha256(str(val).encode()).hexdigest()
        out.append(v)
    return out


def check(rows: list[dict], tags: dict) -> dict:
    res = {}
    for role in POLICY:
        vis = view(rows[:50], tags, role)
        exposed = sorted({c for v in vis for c, x in v.items() if x is not None and tags.get(c) in NEVER_CLEAR.get(role, set())
                          and POLICY[role].get(tags.get(c)) == "clear"})
        res[role] = {"columns_visible": sorted(vis[0].keys()) if vis else [], "violations": exposed}
    res["all_clear"] = all(not v["violations"] for k, v in res.items() if isinstance(v, dict))
    return res
