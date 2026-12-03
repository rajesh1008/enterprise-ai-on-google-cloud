"""A local MCP server exposing Halcyon's remediation tools over stdio.

The argument schema comes from the type annotations (the SDK validates it); the
semantic preconditions and the idempotency store are the server's own code,
because no protocol can know that an account belongs to a case.

    python -m gcplab_ext.agentsys.arms.mcp_server     # speaks MCP on stdin/stdout
"""
from __future__ import annotations
from typing import Annotated, Literal
from pydantic import Field
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
import random
from ..contracts import make_cases, CONTRACT_VERSION

app = MCPServer("halcyon-remediation-tools")
CASES = make_cases(240, random.Random(2706))
DONE: dict[str, dict] = {}
EFFECTS: list = []

CaseId = Annotated[str, Field(pattern=r"^HAL-C-\d{4}$")]
AcctId = Annotated[str, Field(pattern=r"^HAL-ACC-\d{6}$")]
IdemKey = Annotated[str, Field(min_length=16, max_length=80)]


class Refused(ToolError):
    """A deliberate refusal: its text reaches the client (an unexpected crash's does not)."""


def _semantics(case_id: str, account_id: str | None, contract_version: str, amount: int | None = None):
    if contract_version != CONTRACT_VERSION:
        raise Refused("Refused: stale contract version")
    c = CASES.get(case_id)
    if c is None:
        raise Refused("Refused: no such case")
    if account_id is not None and account_id != c["account_id"]:
        raise Refused("Refused: account not on case")
    if amount is not None and amount > c["disputed_fee_pence"]:
        raise Refused("Refused: refund exceeds disputed fee")


def _once(key: str, op: str, ref: str, body: dict) -> dict:
    if key in DONE:
        return {"status": "replayed", **DONE[key]}
    DONE[key] = {"op": op, "ref": ref, **body}
    EFFECTS.append(DONE[key])
    return {"status": "applied", **DONE[key]}


@app.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_case(case_id: CaseId, contract_version: str = CONTRACT_VERSION) -> dict:
    """Read a remediation case."""
    _semantics(case_id, None, contract_version)
    return {"case_id": case_id, **CASES[case_id]}


@app.tool(annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=True))
def place_collections_hold(case_id: CaseId, account_id: AcctId, days: Annotated[int, Field(ge=1, le=60)],
                           idempotency_key: IdemKey, contract_version: str) -> dict:
    """Pause collections activity on the account for the given number of days."""
    _semantics(case_id, account_id, contract_version)
    return _once(idempotency_key, "hold", case_id, {"days": days})


@app.tool(annotations=ToolAnnotations(destructive_hint=True, idempotent_hint=True))
def refund_fee(case_id: CaseId, account_id: AcctId, amount_pence: Annotated[int, Field(ge=1, le=50000)],
               reason: Literal["upheld_dispute", "goodwill", "error_correction"], idempotency_key: IdemKey,
               contract_version: str) -> dict:
    """Refund a disputed fee. At most the disputed amount; once per idempotency key."""
    _semantics(case_id, account_id, contract_version, amount_pence)
    return _once(idempotency_key, "refund", case_id, {"pence": amount_pence})


@app.tool(annotations=ToolAnnotations(destructive_hint=True, idempotent_hint=True))
def send_letter(case_id: CaseId, template: Literal["REM-UPHELD-01", "REM-PARTIAL-02"],
                channel: Literal["post", "secure_message"], idempotency_key: IdemKey, contract_version: str) -> dict:
    """Send the customer letter. Irreversible."""
    _semantics(case_id, None, contract_version)
    return _once(idempotency_key, "letter", case_id, {"template": template})


@app.tool(annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=True))
def close_case(case_id: CaseId, outcome: Literal["upheld_remediated", "partially_upheld"],
               idempotency_key: IdemKey, contract_version: str) -> dict:
    """Close the remediation case."""
    _semantics(case_id, None, contract_version)
    return _once(idempotency_key, "close", case_id, {"outcome": outcome})


@app.tool(annotations=ToolAnnotations(read_only_hint=True))
def effects_count() -> dict:
    """Lab only: how many effects the server applied."""
    return {"effects": len(EFFECTS)}


if __name__ == "__main__":
    app.run()
