def check_write(scope, metadata, case_register):
    if set(scope) != {"customer_key"}:
        return False, f"scope keys must be exactly customer_key, got {sorted(scope)}"
    case_id = (metadata or {}).get("case_id")
    if not case_id:
        return False, "metadata.case_id is required for every memory write"
    owner = case_register.get(case_id)
    if owner is None:
        return False, f"case {case_id} not in the case register"
    if customer_key(owner) != scope["customer_key"]:
        return False, f"key mismatch: case {case_id} belongs to another customer"
    return True, "ok"
