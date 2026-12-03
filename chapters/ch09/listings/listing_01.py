from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types
from ..config import adk_model
from .contract import INSTRUCTION, TOOLS, RECORDED, gemini_retry_options


def build_agent() -> LlmAgent:
    model = adk_model()
    if isinstance(model, str):  # Gemini: the same retry policy as the other implementations
        from google.adk.models.google_llm import Gemini
        model = Gemini(model=model, retry_options=gemini_retry_options())
    return LlmAgent(name="noc_intake", model=model, instruction=INSTRUCTION,
                    tools=list(TOOLS.values()))


async def run_case(case_id: str, runner: InMemoryRunner | None = None) -> dict:
    runner = runner or InMemoryRunner(agent=build_agent(), app_name="gcplab")
    session = await runner.session_service.create_session(app_name="gcplab", user_id="reviewer-01")
    msg = types.Content(role="user", parts=[types.Part(text=f"Process case {case_id}.")])
    events, usage = [], {"model_calls": 0, "input": 0, "output": 0, "thoughts": 0}
    async for ev in runner.run_async(user_id="reviewer-01", session_id=session.id, new_message=msg):
        if ev.usage_metadata:
            um = ev.usage_metadata
            usage["model_calls"] += 1
            usage["input"] += um.prompt_token_count or 0
            usage["output"] += um.candidates_token_count or 0
            usage["thoughts"] += um.thoughts_token_count or 0
        ...  # collect calls, responses and text into events
    return {"case_id": case_id, "recorded": RECORDED.get(case_id), "events": events, "usage": usage}
