def route(noc_type, score, policy_cutoffs=(0.05, 0.20)):
    low, high = policy_cutoffs
    if noc_type == "lock":        # the applicant asked lenders not to lend
        return {"route": "decline_and_refer", "uses_score": False}
    if noc_type == "password":    # verify through the trusted channel first
        return {"route": "hold_verify_applicant", "uses_score": False}
    if noc_type in ("dispute", "unclear"):
        return {"route": "human_review", "priority": "high" if score["pd_12m"] >= high else "normal",
                "uses_score": True}
    if score["pd_12m"] < low:
        return {"route": "straight_through_eligible", "uses_score": True}
    return {"route": "human_review", "priority": "high" if score["pd_12m"] >= high else "normal",
            "uses_score": True}
