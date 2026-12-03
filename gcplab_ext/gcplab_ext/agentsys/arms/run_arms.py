"""Run the protocol and framework arms and write runs/ch27a_protocol_arms.json.

    pip install -r requirements-agentsys.txt
    PYTHONPATH=. python -m gcplab_ext.agentsys.arms.run_arms

MCP: a real MCP server (stdio subprocess) and client from the `mcp` package.
A2A: two real A2A 1.0 servers from `a2a-sdk` on 127.0.0.1, one deduplicating.
LangGraph: a graph with an approval interrupt and an in-memory checkpointer.
ADK: an ADK 2 graph Workflow whose node has a RetryConfig.
No model is called anywhere. Identifiers that the libraries randomise (task ids,
timestamps) are not written to the record, so reruns are byte-identical.
"""
from __future__ import annotations
import asyncio
import json
import pathlib
import random
import socket
import subprocess
import sys
import time
from importlib.metadata import version

from .. import contracts


# ------------------------------------------------------------------ MCP
async def mcp_arm() -> dict:
    from mcp import Client, StdioServerParameters
    rng = random.Random(2706)
    cases = contracts.make_cases(240, rng)
    proposals = []
    for cid in sorted(cases):
        for st in range(5):
            proposals.append((cid, *contracts.propose(rng, cases, cid, st, 0.30)))
    res = {d: {"injected": 0, "rejected_by_sdk_validation": 0, "rejected_by_server_semantics": 0,
               "rejected_tool_not_offered": 0, "accepted": 0} for d in contracts.DEFECTS}
    clean = {"calls": 0, "rejected": 0}
    params = StdioServerParameters(command=sys.executable, args=["-m", "gcplab_ext.agentsys.arms.mcp_server"],
                                   cwd=str(pathlib.Path(__file__).resolve().parents[3]))
    async with Client(params) as c:
        proto = c.protocol_version
        tools = await c.list_tools()
        listing = {t.name: {"read_only_hint": t.annotations.read_only_hint if t.annotations else None,
                            "destructive_hint": t.annotations.destructive_hint if t.annotations else None,
                            "idempotent_hint": t.annotations.idempotent_hint if t.annotations else None,
                            "additionalProperties": t.input_schema.get("additionalProperties")}
                   for t in tools.tools}
        for cid, tool, args, defect in proposals:
            r = await c.call_tool(tool, args)
            text = r.content[0].text if r.content else ""
            if defect is None:
                clean["calls"] += 1
                clean["rejected"] += bool(r.is_error)
                continue
            row = res[defect]
            row["injected"] += 1
            if not r.is_error:
                row["accepted"] += 1
            elif "Refused:" in text:
                row["rejected_by_server_semantics"] += 1
            elif "Unknown tool" in text:
                row["rejected_tool_not_offered"] += 1
            else:
                row["rejected_by_sdk_validation"] += 1
        # replay with the same key, and an undeclared extra argument
        a = {"case_id": "HAL-C-0007", "account_id": cases["HAL-C-0007"]["account_id"], "amount_pence": 100,
             "reason": "goodwill", "idempotency_key": "HAL-C-0007:goodwill:0001", "contract_version":
             contracts.CONTRACT_VERSION}
        first = json.loads((await c.call_tool("refund_fee", a)).content[0].text)["status"]
        second = json.loads((await c.call_tool("refund_fee", a)).content[0].text)["status"]
        extra = await c.call_tool("refund_fee", {**a, "idempotency_key": "HAL-C-0007:goodwill:0002",
                                                 "approved_by": "nobody"})
        effects = json.loads((await c.call_tool("effects_count", {})).content[0].text)["effects"]
    return {"protocol_version_negotiated": proto, "tools": listing, "defects": res, "clean": clean,
            "same_key_twice": [first, second], "undeclared_argument_accepted": not extra.is_error,
            "server_effects_applied": effects}


# ------------------------------------------------------------------ A2A
def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _start(port: int, dedupe: bool):
    args = [sys.executable, "-m", "gcplab_ext.agentsys.arms.a2a_partner", str(port)] + (["--dedupe"] if dedupe else [])
    proc = subprocess.Popen(args, cwd=str(pathlib.Path(__file__).resolve().parents[3]),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import httpx
    for _ in range(100):
        try:
            httpx.get(f"http://127.0.0.1:{port}/.well-known/agent-card.json", timeout=0.5)
            return proc
        except Exception:
            time.sleep(0.1)
    proc.kill()
    raise RuntimeError("A2A server did not start")


async def _a2a_once(port: int) -> dict:
    import httpx
    from a2a.client import A2ACardResolver, ClientConfig, create_client
    from a2a.types import Message, Part, Role, SendMessageRequest
    from google.protobuf import json_format
    from google.protobuf.struct_pb2 import Value
    async with httpx.AsyncClient() as hc:
        card = await A2ACardResolver(httpx_client=hc, base_url=f"http://127.0.0.1:{port}").get_agent_card()
    offered = {"skills": [s.id for s in card.skills], "card_version": card.version,
               "interfaces": [[i.protocol_binding, i.protocol_version] for i in card.supported_interfaces],
               "input_modes": list(card.default_input_modes)}
    ok = ("cra_amendment" in offered["skills"] and card.version.split(".")[0] == "1"
          and ["JSONRPC", "1.0"] in offered["interfaces"] and "application/json" in offered["input_modes"])
    client = await create_client(agent=card, client_config=ClientConfig(streaming=False))

    async def send(mid: str, payload: dict):
        v = Value()
        json_format.ParseDict(payload, v)
        msg = Message(message_id=mid, role=Role.ROLE_USER, parts=[Part(data=v)])
        state, art = None, None
        async for chunk in client.send_message(SendMessageRequest(message=msg)):
            t = chunk.task if chunk.HasField("task") else None
            if t is not None:
                state = TaskStateName(t.status.state)
                for a in t.artifacts:
                    for p in a.parts:
                        if p.WhichOneof("content") == "data":
                            art = json_format.MessageToDict(p.data)
        return state, art

    body = {"case_id": "HAL-C-0003", "account_id": "HAL-ACC-100003", "field": "arrears_marker"}
    s1, a1 = await send("HAL-C-0003:cra:0001", body)
    s2, a2 = await send("HAL-C-0003:cra:0001", body)          # the same message, retried after a timeout
    s3, _ = await send("HAL-C-0003:cra:0002", {"case_id": "HAL-C-0003"})
    await client.close()
    async with httpx.AsyncClient() as hc:
        held = (await hc.get(f"http://127.0.0.1:{port}/lab/amendments")).json()["amendments"]
        bad = (await hc.post(f"http://127.0.0.1:{port}/", headers={"A2A-Version": "0.5"},
                             json={"jsonrpc": "2.0", "id": 1, "method": "SendMessage",
                                   "params": {"message": {"messageId": "x", "role": "ROLE_USER",
                                                          "parts": [{"text": "hi"}]}}})).json()
    return {"card_offered": offered, "negotiation_accepted": ok,
            "first_send": [s1, a1 and a1["status"]], "same_message_id_again": [s2, a2 and a2["status"]],
            "missing_fields": s3, "amendments_held_by_partner": held,
            "unsupported_version_error": bad.get("error", {}).get("code")}


def TaskStateName(v) -> str:
    from a2a.types import TaskState
    return TaskState.Name(v)


def a2a_arm() -> dict:
    out = {}
    for label, dedupe in [("executor_without_dedupe", False), ("executor_dedupes_on_message_id", True)]:
        port = _free_port()
        proc = _start(port, dedupe)
        try:
            out[label] = asyncio.run(_a2a_once(port))
        finally:
            proc.terminate()
            proc.wait()
    return out


# ------------------------------------------------------------------ LangGraph
def langgraph_arm() -> dict:
    from typing import TypedDict
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command, interrupt
    out = {}
    for label, keyed in [("unkeyed_refund", False), ("keyed_refund", True)]:
        ledger, by_key, pre_interrupt_runs, fail = [], {}, {"n": 0}, {"n": 1}

        class S(TypedDict):
            case: str
            approved: bool
            refunded: bool

        def approve(s):
            pre_interrupt_runs["n"] += 1                 # code before interrupt() runs again on resume
            d = interrupt({"ask": "approve remediation plan", "case": s["case"]})
            return {"approved": d == "approve"}

        def refund(s):
            k = f"{s['case']}:refund_fee"
            if not keyed or k not in by_key:
                ledger.append(k)
                by_key[k] = True
            if fail["n"]:
                fail["n"] -= 1
                raise RuntimeError("worker lost after the refund")
            return {"refunded": True}

        g = StateGraph(S)
        g.add_node("approve", approve)
        g.add_node("refund", refund)
        g.add_edge(START, "approve")
        g.add_edge("approve", "refund")
        g.add_edge("refund", END)
        saver = InMemorySaver()
        cfg = {"configurable": {"thread_id": "HAL-C-0003"}}
        app = g.compile(checkpointer=saver)
        first = app.invoke({"case": "HAL-C-0003", "approved": False, "refunded": False}, cfg)
        paused = "__interrupt__" in first
        try:
            app.invoke(Command(resume="approve"), cfg)
            crashed = False
        except RuntimeError:
            crashed = True
        app2 = g.compile(checkpointer=saver)              # a new worker, the same checkpointer
        next_nodes = list(app2.get_state(cfg).next)
        final = app2.invoke(None, cfg)
        out[label] = {"paused_for_approval": paused, "crashed_after_effect": crashed,
                      "resumed_at": next_nodes, "final_refunded": final["refunded"],
                      "refund_effects": len(ledger), "approve_node_runs": pre_interrupt_runs["n"]}
    return out


# ------------------------------------------------------------------ ADK
def adk_arm() -> dict:
    from google.adk.runners import InMemoryRunner
    from google.adk.workflow import START, FunctionNode, RetryConfig, Workflow
    from google.genai import types
    import logging
    logging.disable(logging.CRITICAL)
    out = {}
    for label, keyed in [("unkeyed_link", False), ("keyed_link", True)]:
        state = {"calls": 0, "effects": [], "keys": set()}

        def claim(node_input) -> dict:
            return {"case": "HAL-C-0003"}

        def link(node_input: dict) -> dict:
            state["calls"] += 1
            k = f"{node_input['case']}:link"
            if not keyed or k not in state["keys"]:
                state["effects"].append(k)
                state["keys"].add(k)
            if state["calls"] < 3:
                raise ConnectionError("timeout after the write")
            return {**node_input, "linked": True}

        node = FunctionNode(func=link, name="link", retry_config=RetryConfig(
            max_attempts=5, initial_delay=0.01, backoff_factor=2.0, jitter=0.0, exceptions=[ConnectionError]))
        wf = Workflow(name="remediation_link", edges=[(START, claim, node)])

        async def go():
            r = InMemoryRunner(agent=wf, app_name="halcyon")
            s = await r.session_service.create_session(app_name="halcyon", user_id="lab")
            n = 0
            async for _e in r.run_async(user_id="lab", session_id=s.id,
                                        new_message=types.Content(role="user", parts=[types.Part(text="go")])):
                n += 1
            return n
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            asyncio.run(go())
        out[label] = {"node_attempts": state["calls"], "write_effects": len(state["effects"])}
    return out


def main(out_dir: str = "runs"):
    import logging
    logging.disable(logging.CRITICAL)
    pk = ["mcp", "a2a-sdk", "langgraph", "langgraph-checkpoint", "google-adk", "google-genai", "pydantic",
          "jsonschema"]
    result = {"chapter": "27A", "generated_on": "2026-12-01", "packages": {p: version(p) for p in pk},
              "note": "Executed locally. No model call, no Google Cloud call, network limited to 127.0.0.1.",
              "mcp": asyncio.run(mcp_arm()), "a2a": a2a_arm(), "langgraph": langgraph_arm(), "adk": adk_arm()}
    p = pathlib.Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    f = p / "ch27a_protocol_arms.json"
    f.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    print(f"wrote {f}")


if __name__ == "__main__":
    main(*(sys.argv[1:2]))
