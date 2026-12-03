"""How the notice-of-correction flow uses the score without letting an agent own it.

The notice-review agent (Chapter 13 onwards) classifies the notice text. The credit
model scores structured bureau and application data. A deterministic routing policy,
not the agent, combines them. The agent sees the score only as cited evidence for its
reviewer note.
"""
from __future__ import annotations

TOOL_DECLARATION = {
    "name": "get_credit_risk_evidence",
    "description": ("Return the champion probability-of-default evidence for an application. "
                    "Structured inputs only. The result is evidence for a human reviewer; it is "
                    "not a decision and must be quoted, not paraphrased."),
    "parameters": {"type": "object", "additionalProperties": False,
                   "properties": {"application_id": {"type": "string", "pattern": "^HAL-APP-[0-9]{6}$"}},
                   "required": ["application_id"]},
}


def route(noc_type: str | None, score: dict, policy_cutoffs=(0.05, 0.20)) -> dict:
    """Deterministic routing: notice types dominate; the score sets queue priority.

    lock      -> decline-with-referral: the applicant asked lenders not to lend. No score overrides it.
    password  -> hold: contact the applicant through the verified channel first.
    dispute / unclear -> human review, with the score as context.
    no notice -> straight-through only for band A/B, otherwise human review.
    """
    low, high = policy_cutoffs
    if noc_type == "lock":
        return {"route": "decline_and_refer", "reason": "notice requests no new credit", "uses_score": False}
    if noc_type == "password":
        return {"route": "hold_verify_applicant", "reason": "notice requests password verification", "uses_score": False}
    if noc_type in ("dispute", "unclear"):
        prio = "high" if score["pd_12m"] >= high else "normal"
        return {"route": "human_review", "priority": prio, "reason": f"notice type {noc_type}", "uses_score": True}
    if score["pd_12m"] < low:
        return {"route": "straight_through_eligible", "reason": "band A/B and no notice", "uses_score": True}
    return {"route": "human_review", "priority": "high" if score["pd_12m"] >= high else "normal",
            "reason": "score above straight-through cutoff", "uses_score": True}
