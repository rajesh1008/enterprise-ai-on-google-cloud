# gcplab/guards/analyze.py (excerpt): the severe-direction cross-check.
def crosscheck_severe(item, row) -> bool:
    r = rules.classify(item["text"])["noc_type"]; a = row["notice_type"] or "missing"
    return r in ("lock", "password") and a != r and not (r == "password" and a == "lock")
