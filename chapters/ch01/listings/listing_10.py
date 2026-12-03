def describe_boundary() -> dict:
    """Report where this agent is running and which controls are actually in force."""
    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    return {
        "project": project or "none configured",
        "runtime": "Agent Runtime" if os.environ.get("GOOGLE_CLOUD_AGENT_ENGINE_ID")
                   else "local process (not deployed)",
        "vpc_sc_perimeter": os.environ.get("GCPLAB_PERIMETER",
            "none verified (no project, so no perimeter applies)" if not project else
            "none verified (the sandbox project has no VPC Service Controls perimeter configured)"),
        "principal": _principal(),   # the kind of identity, never its email or key
        "model_string": model_string(),
        ...
    }

agent = LlmAgent(
    name="hello_halcyon",
    model=adk_model(),
    instruction=(
        "You are the Chapter 1 hello-agent for a synthetic bank called Halcyon. "
        "Call describe_boundary, then answer in at most four plain sentences: where you are "
        "running, which principal you act as, whether a data perimeter applies, and which "
        "model string you are. Report only what the tool returned. Do not claim any control "
        "the tool did not report."),
    tools=[describe_boundary],
)
