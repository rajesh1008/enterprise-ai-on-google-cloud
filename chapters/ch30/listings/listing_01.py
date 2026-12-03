def ap21(s, guard=True):
    bad, n, empty = [], 0, []
    for name, svc in s["services"].items():
        n += svc["calls_billing"]
        if svc["calls_billing"] == 0 and svc["calls_ledger"] == 0:
            empty.append(name); continue
        if svc["calls_billing"] != svc["calls_ledger"]:
            bad.append(f"{name}: billing shows {svc['calls_billing']} calls, "
                       f"ledger {svc['calls_ledger']}")
    return traffic(bad, n, empty, guard)


def traffic(bad, n, empty, guard):
    if bad:
        return R("FAIL", n, "; ".join(bad))
    if empty and guard:
        return R("NO_EVIDENCE", n, "no traffic in: " + ", ".join(empty))
    return R("PASS", n, "")  # detail abridged
