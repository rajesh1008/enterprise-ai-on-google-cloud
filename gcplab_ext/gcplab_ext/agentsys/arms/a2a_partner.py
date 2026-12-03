"""A local A2A 1.0 server for the partner credit-reference agency's amendment
agent (synthetic), on 127.0.0.1 only.

    python -m gcplab_ext.agentsys.arms.a2a_partner PORT [--dedupe]

With --dedupe the executor treats the client's messageId as an idempotency key
(the A2A specification says Send Message MAY be idempotent and agents MAY use
messageId to detect duplicates). Without it, every message is new work.
"""
from __future__ import annotations
import sys
import uvicorn
from google.protobuf import json_format
from google.protobuf.struct_pb2 import Value
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from a2a.helpers import new_task_from_user_message, new_text_message
from a2a.server.agent_execution import AgentExecutor
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill, Part, TaskState

AMENDMENTS: list[dict] = []
BY_MESSAGE: dict[str, str] = {}
REQUIRED = {"case_id", "account_id", "field"}


class AmendmentExecutor(AgentExecutor):
    def __init__(self, dedupe: bool):
        self.dedupe = dedupe

    async def execute(self, context, event_queue: EventQueue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        if not context.current_task:
            await event_queue.enqueue_event(task)
        up = TaskUpdater(event_queue=event_queue, task_id=task.id, context_id=task.context_id)
        data = None
        for p in context.message.parts:
            if p.WhichOneof("content") == "data":
                data = json_format.MessageToDict(p.data)
        if not isinstance(data, dict) or not REQUIRED <= set(data):
            await up.update_status(state=TaskState.TASK_STATE_REJECTED,
                                   message=new_text_message("missing case_id, account_id or field"))
            return
        mid = context.message.message_id
        if self.dedupe and mid in BY_MESSAGE:
            ref, status = BY_MESSAGE[mid], "replayed"
        else:
            ref = f"CRA-AMD-{len(AMENDMENTS) + 1:05d}"
            AMENDMENTS.append({"ref": ref, **data})
            BY_MESSAGE[mid] = ref
            status = "applied"
        v = Value()
        json_format.ParseDict({"amendment_ref": ref, "status": status, "amendments_held": len(AMENDMENTS)}, v)
        await up.add_artifact(parts=[Part(data=v)])
        await up.update_status(state=TaskState.TASK_STATE_COMPLETED, message=new_text_message("accepted"))

    async def cancel(self, context, event_queue):
        raise NotImplementedError


def card(port: int) -> AgentCard:
    return AgentCard(
        name="cra-partner-agent", description="Synthetic partner agent that files credit-file amendments.",
        version="1.2.0", default_input_modes=["application/json"], default_output_modes=["application/json"],
        capabilities=AgentCapabilities(streaming=False),
        supported_interfaces=[AgentInterface(protocol_binding="JSONRPC", url=f"http://127.0.0.1:{port}",
                                             protocol_version="1.0")],
        skills=[AgentSkill(id="cra_amendment", name="Credit-file amendment",
                           description="File an amendment to a customer's credit file. Input: case_id, account_id, field.",
                           tags=["cra", "amendment", "v1.2.0"], input_modes=["application/json"],
                           output_modes=["application/json"])])


def main():
    port = int(sys.argv[1])
    dedupe = "--dedupe" in sys.argv
    c = card(port)
    handler = DefaultRequestHandler(agent_executor=AmendmentExecutor(dedupe), task_store=InMemoryTaskStore(),
                                    agent_card=c)

    async def count(_req):
        return JSONResponse({"amendments": len(AMENDMENTS)})

    app = Starlette(routes=[*create_agent_card_routes(c), *create_jsonrpc_routes(handler, "/"),
                            Route("/lab/amendments", count)])
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
