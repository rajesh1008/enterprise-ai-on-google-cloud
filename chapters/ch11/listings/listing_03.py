def s06_agent():
    return LlmAgent(
        name="s06_adverse_media", model=MODEL, instruction=S06_INSTRUCTION,
        tools=[get_profile, get_hit, record_triage],
        before_agent_callback=_tag,
        description="S06: triage adverse-media hits (the one tool loop).")

def _tag(callback_context):
    callback_context.state["served_by"] = os.environ.get("GCPLAB_REVISION_TAG", "r1")
    callback_context.state["runtime"] = (
        "agent-runtime" if os.environ.get("GOOGLE_CLOUD_AGENT_ENGINE_ID") else "local")
