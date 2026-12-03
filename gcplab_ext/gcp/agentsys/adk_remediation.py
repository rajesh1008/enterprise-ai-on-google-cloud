"""Chapter 27A. The remediation flow as an ADK 2 graph Workflow (no model in the path).

STATUS: STATIC for the Google Cloud parts. The Workflow/FunctionNode/RetryConfig
shape was EXECUTED locally without a model in gcplab_ext/agentsys/arms/run_arms.py
(google-adk 2.15.1). The deployment, VertexAiSessionService and Agent Runtime
parts were never run and need GCP. Notes from the ADK documentation read
1 Dec 2026:
  * RetryConfig's attempt counter is held in memory and is not persisted across a
    resume; jitter defaults to 1.0, so set 0.0 where reruns must be repeatable.
  * Resume (ResumabilityConfig) re-runs an unfinished tool at least once: tools must
    be idempotent. Do not change a stopped workflow before resuming it.
  * Tool confirmation is not supported with VertexAiSessionService or
    DatabaseSessionService, so Halcyon takes the approval through the Workflows
    callback (remediation_saga.workflows.yaml), not through ADK confirmation.
"""
from google.adk.apps import App, ResumabilityConfig
from google.adk.workflow import START, FunctionNode, RetryConfig, Workflow

TRANSIENT = RetryConfig(max_attempts=5, initial_delay=2.0, max_delay=60.0, backoff_factor=2.0, jitter=0.0,
                        exceptions=[ConnectionError, "TimeoutError"])


def open_plan(node_input: dict) -> dict:
    # POST /plans with Idempotency-Key f"{case}:open_plan"
    return {**node_input, "plan": "open"}


def hold_collections(node_input: dict) -> dict:
    return {**node_input, "hold": "placed"}


def submit_cra(node_input: dict) -> dict:
    # A2A SendMessage to the partner, messageId f"{case}:cra" (see a2a_on_agent_runtime.py)
    return {**node_input, "cra": "submitted"}


root_agent = Workflow(
    name="remediation",
    edges=[(START,
            FunctionNode(func=open_plan, name="open_plan", retry_config=TRANSIENT),
            FunctionNode(func=hold_collections, name="hold_collections", retry_config=TRANSIENT),
            FunctionNode(func=submit_cra, name="submit_cra", retry_config=TRANSIENT))],
)

app = App(name="halcyon_remediation", root_agent=root_agent,
          resumability_config=ResumabilityConfig(is_resumable=True))
