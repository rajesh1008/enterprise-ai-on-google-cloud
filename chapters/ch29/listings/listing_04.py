PRIMARY = {"register", "run_record", "ledger", "decision_record",
           "review_record", "billing_export"}

def check(M):
    return [{"metric": k, "finding": "no primary evidence source; refused",
             "sources": [s["ref"] for s in m["sources"]]}
            for k, m in M.items()
            if not any(s["kind"] in PRIMARY for s in m["sources"])]
