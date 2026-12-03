"""Data-quality rules on the silver table, written once and mapped to Knowledge Catalog rule types.

Each rule has a dimension, a threshold and the Knowledge Catalog (Dataplex) auto data-quality rule type it
corresponds to in gcp/dataeng/datascan_quality.yaml (static). Here they run on the local rows.
"""
from __future__ import annotations
import datetime as dt, re
from .events import BUSINESS_DATE

RULES = [  # id, dimension, column, Knowledge Catalog rule type, threshold (pass ratio); the last is a warning-level
           # business rule: a few deceased accounts legitimately carry arrears while the estate is settled
    ("account_ref_not_null", "completeness", "account_ref", "nonNullExpectation", 1.0),
    ("account_ref_unique", "uniqueness", "account_ref", "uniquenessExpectation", 1.0),
    ("account_ref_pattern", "conformity", "account_ref", "regexExpectation", 1.0),
    ("status_in_set", "conformity", "status", "setExpectation", 1.0),
    ("balance_range", "accuracy", "balance_pence", "rangeExpectation", 1.0),
    ("last_updated_not_future", "accuracy", "last_updated", "rowConditionExpectation", 1.0),
    ("deceased_not_in_arrears_collections", "consistency", "status", "rowConditionExpectation", 0.95),
]


def run(silver: list[dict]) -> dict:
    n = len(silver) or 1
    refs = [r["account_ref"] for r in silver]
    res = {}
    for rid, dim, col, kc, thr in RULES:
        if rid == "account_ref_not_null":
            ok = sum(1 for r in silver if r.get("account_ref"))
        elif rid == "account_ref_unique":
            ok = n - (len(refs) - len(set(refs)))
        elif rid == "account_ref_pattern":
            ok = sum(1 for r in silver if re.fullmatch(r"[0-9A-Z]{12}", r["account_ref"]))
        elif rid == "status_in_set":
            ok = sum(1 for r in silver if r["status"] in {"active", "dormant", "deceased", "frozen"})
        elif rid == "balance_range":
            ok = sum(1 for r in silver if -10_000_000 <= r["balance_pence"] <= 10_000_000)
        elif rid == "last_updated_not_future":
            ok = sum(1 for r in silver if dt.date.fromisoformat(r["last_updated"]) <= BUSINESS_DATE)
        else:  # a business-consistency rule: few deceased accounts should still be flagged in arrears
            ok = n - sum(1 for r in silver if r["status"] == "deceased" and r["in_arrears"])
        ratio = round(ok / n, 4)
        res[rid] = {"dimension": dim, "column": col, "knowledge_catalog_rule": kc, "pass_ratio": ratio,
                    "threshold": thr, "passed": ratio >= thr}
    return {"rows": len(silver), "rules": res, "all_passed": all(r["passed"] for r in res.values())}
