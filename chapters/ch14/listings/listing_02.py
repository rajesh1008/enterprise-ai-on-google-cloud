def needs_reviewer(case_id: str, noc_type: str, letter_ref: str) -> bool:
    """Policy HR-1: a reviewer confirms every lock letter and every case below high confidence."""
    c = CASES.get(case_id, {})
    return noc_type == "lock" or c.get("confidence") != "high"

agent = LlmAgent(name="s12_sender", model=adk_model(), instruction=INSTR,
                 tools=[get_case_summary,
                        FunctionTool(send_notice_letter, require_confirmation=needs_reviewer)])
