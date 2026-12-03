def check_before_send(action: dict, decision: dict) -> tuple[bool, str]:
    if decision.get("decision") != "approve":
        return False, "not approved"
    if decision.get("item_hash") != item_hash(action):
        return False, "hash mismatch: the action changed after approval"
    if decision.get("reviewer") in (None, "", action.get("drafted_by")):
        return False, "reviewer missing or same principal as drafter"
    return True, "ok"
