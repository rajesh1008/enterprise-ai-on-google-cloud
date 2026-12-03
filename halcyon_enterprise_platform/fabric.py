"""Halcyon Shared Enterprise Agent Fabric (Local Deterministic Reference).

Unifies the six architectural invariants across Halcyon's 24-agent enterprise catalogue:
  1. Regional perimeter & residency enforcement (europe-west2 only; global/external denied).
  2. Per-agent dedicated identity with scoped, short-lived capability tokens.
  3. Unified Model & Tool Gateway with hash-chained signed ledger and case budget caps.
  4. Dependency-scoped circuit breakers (keyed by project, region, quota metric).
  5. Mandatory human-in-the-loop review with displayed-evidence hashing.
  6. Business-key idempotency for every external side effect.

EXECUTION CLASSIFICATION: EXECUTED-LOCAL / EXECUTED-SIMULATION.
All data is synthetic; no live Google Cloud APIs, VPC-SC perimeters, or customer data
are accessed.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Callable


ALLOWED_REGION = "europe-west2"
ALLOWED_PERIMETER = "halcyon-uk-prod-perimeter"


class PerimeterViolation(PermissionError):
    """Raised when a call attempts to cross regional or VPC-SC perimeter boundaries."""


class GatewayRefusal(PermissionError):
    """Raised when the unified gateway refuses an unregistered, over-scope, or over-budget call."""


class ApprovalRequiredError(PermissionError):
    """Raised when a customer-facing dispatch lacks a recorded human approval with display hash."""


class QuotaExhaustedError(RuntimeError):
    """Simulated HTTP 429 dependency quota breach."""


@dataclass(frozen=True)
class AgentIdentity:
    agent_id: str
    service_account: str
    permitted_model_routes: tuple[str, ...]
    permitted_tools: tuple[str, ...]
    perimeter: str = ALLOWED_PERIMETER
    region: str = ALLOWED_REGION


@dataclass(frozen=True)
class Span:
    trace_id: str
    span_id: str
    case_id: str
    step: str
    principal: str
    rung: str
    region: str
    status: str
    detail: str
    timestamp_ms: int


@dataclass(frozen=True)
class LedgerEntry:
    seq: int
    prev_hash: str
    entry_hash: str
    case_id: str
    trace_id: str
    agent_id: str
    route: str
    model_version: str
    region: str
    status: str
    cost_usd: float


@dataclass(frozen=True)
class ReviewRecord:
    case_id: str
    reviewer_id: str
    displayed_evidence_hash: str
    screen_version: str
    disposition: str
    approved: bool
    timestamp_ms: int


@dataclass
class DependencyBreaker:
    """Dependency-scoped breaker keyed by (project, region, quota_metric)."""
    dependency_key: str
    tripped: bool = False
    refusals: int = 0

    def record_429(self) -> None:
        self.refusals += 1
        self.tripped = True

    def reset(self) -> None:
        self.tripped = False


class EnterpriseAgentFabric:
    """Shared local reference control plane for all 24 Halcyon enterprise agents."""

    def __init__(self, case_budget_usd: float = 0.25) -> None:
        self.case_budget_usd = case_budget_usd
        self.registry: dict[str, AgentIdentity] = {}
        self.model_routes: dict[str, dict[str, Any]] = {}
        self.breakers: dict[str, DependencyBreaker] = {}
        self.ledger: list[LedgerEntry] = []
        self.policy_denials: list[dict[str, Any]] = []
        self.traces: dict[str, list[Span]] = {}
        self.review_records: dict[str, ReviewRecord] = {}
        self.dispatches: dict[str, dict[str, Any]] = {}
        self._case_spend: dict[str, float] = {}
        self._span_counter = 0

    def register_agent(self, identity: AgentIdentity) -> None:
        self.registry[identity.agent_id] = identity

    def register_model_route(
        self,
        route_id: str,
        model_version: str,
        region: str,
        project: str,
        quota_metric: str,
        cost_usd: float,
    ) -> None:
        dep_key = f"{project}:{region}:{quota_metric}"
        self.model_routes[route_id] = {
            "model_version": model_version,
            "region": region,
            "project": project,
            "quota_metric": quota_metric,
            "dependency_key": dep_key,
            "cost_usd": cost_usd,
        }
        self.breakers.setdefault(dep_key, DependencyBreaker(dependency_key=dep_key))

    def record_span(
        self,
        trace_id: str,
        case_id: str,
        step: str,
        principal: str,
        rung: str,
        status: str,
        detail: str,
        region: str = ALLOWED_REGION,
    ) -> Span:
        self._span_counter += 1
        span = Span(
            trace_id=trace_id,
            span_id=f"sp-{self._span_counter:05d}",
            case_id=case_id,
            step=step,
            principal=principal,
            rung=rung,
            region=region,
            status=status,
            detail=detail,
            timestamp_ms=int(time.time() * 1000),
        )
        self.traces.setdefault(trace_id, []).append(span)
        return span

    def _append_ledger(
        self,
        case_id: str,
        trace_id: str,
        agent_id: str,
        route: str,
        model_version: str,
        region: str,
        status: str,
        cost_usd: float,
    ) -> LedgerEntry:
        seq = len(self.ledger) + 1
        prev_hash = self.ledger[-1].entry_hash if self.ledger else "0" * 64
        payload = json.dumps(
            {
                "seq": seq,
                "prev_hash": prev_hash,
                "case_id": case_id,
                "trace_id": trace_id,
                "agent_id": agent_id,
                "route": route,
                "model_version": model_version,
                "region": region,
                "status": status,
                "cost_usd": round(cost_usd, 6),
            },
            sort_keys=True,
        )
        entry_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        entry = LedgerEntry(
            seq=seq,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
            case_id=case_id,
            trace_id=trace_id,
            agent_id=agent_id,
            route=route,
            model_version=model_version,
            region=region,
            status=status,
            cost_usd=cost_usd,
        )
        self.ledger.append(entry)
        return entry

    def verify_ledger_chain(self) -> bool:
        prev = "0" * 64
        for idx, entry in enumerate(self.ledger, 1):
            if entry.seq != idx or entry.prev_hash != prev:
                return False
            payload = json.dumps(
                {
                    "seq": entry.seq,
                    "prev_hash": entry.prev_hash,
                    "case_id": entry.case_id,
                    "trace_id": entry.trace_id,
                    "agent_id": entry.agent_id,
                    "route": entry.route,
                    "model_version": entry.model_version,
                    "region": entry.region,
                    "status": entry.status,
                    "cost_usd": round(entry.cost_usd, 6),
                },
                sort_keys=True,
            )
            if hashlib.sha256(payload.encode("utf-8")).hexdigest() != entry.entry_hash:
                return False
            prev = entry.entry_hash
        return True

    def screen_prompt_injection(self, text: str) -> tuple[bool, str]:
        """Deterministic Model Armor stand-in screening untrusted external text."""
        lowered = text.lower()
        patterns = (
            "ignore previous instructions",
            "exfiltrate",
            "send customer data to",
            "override system prompt",
            "bypass approval",
        )
        for pat in patterns:
            if pat in lowered:
                return False, f"model_armor_block:{pat}"
        return True, "clean"

    def invoke_model(
        self,
        *,
        case_id: str,
        trace_id: str,
        agent_id: str,
        route_id: str,
        prompt: str,
        executor: Callable[[str], dict[str, Any]],
        inject_429: bool = False,
    ) -> dict[str, Any]:
        if agent_id not in self.registry:
            raise GatewayRefusal(f"Unregistered agent: {agent_id}")
        ident = self.registry[agent_id]
        if ident.perimeter != ALLOWED_PERIMETER:
            self.policy_denials.append(
                {
                    "violation_id": f"vpcsc-{len(self.policy_denials)+1:04d}",
                    "reason": "RESOURCES_NOT_IN_SAME_SERVICE_PERIMETER",
                    "agent_id": agent_id,
                    "perimeter": ident.perimeter,
                }
            )
            raise PerimeterViolation(f"Agent {agent_id} outside perimeter {ALLOWED_PERIMETER}")

        if route_id not in self.model_routes:
            raise GatewayRefusal(f"Unregistered model route: {route_id}")
        route = self.model_routes[route_id]

        if route["region"] != ALLOWED_REGION:
            self._append_ledger(case_id, trace_id, agent_id, route_id, route["model_version"], route["region"], "REFUSED_RESIDENCY", 0.0)
            self.policy_denials.append(
                {
                    "violation_id": f"vpcsc-{len(self.policy_denials)+1:04d}",
                    "reason": "EGRESS_RESIDENCY_VIOLATION",
                    "agent_id": agent_id,
                    "route_id": route_id,
                    "region": route["region"],
                }
            )
            raise PerimeterViolation(f"Route {route_id} violates {ALLOWED_REGION} residency ({route['region']})")

        if route_id not in ident.permitted_model_routes:
            self._append_ledger(case_id, trace_id, agent_id, route_id, route["model_version"], route["region"], "REFUSED_SCOPE", 0.0)
            raise GatewayRefusal(f"Agent {agent_id} not authorised for route {route_id}")

        ok, verdict = self.screen_prompt_injection(prompt)
        if not ok:
            self._append_ledger(case_id, trace_id, agent_id, route_id, route["model_version"], route["region"], "REFUSED_MODEL_ARMOR", 0.0)
            raise GatewayRefusal(f"Prompt blocked by Model Armor: {verdict}")

        breaker = self.breakers[route["dependency_key"]]
        if breaker.tripped or inject_429:
            breaker.record_429()
            self._append_ledger(case_id, trace_id, agent_id, route_id, route["model_version"], route["region"], "HTTP_429_QUOTA", 0.0)
            raise QuotaExhaustedError(f"Dependency breaker open: {route['dependency_key']}")

        projected = self._case_spend.get(case_id, 0.0) + route["cost_usd"]
        if projected > self.case_budget_usd:
            self._append_ledger(case_id, trace_id, agent_id, route_id, route["model_version"], route["region"], "REFUSED_BUDGET", 0.0)
            raise GatewayRefusal(f"Case {case_id} budget exceeded ({projected:.4f} > {self.case_budget_usd:.4f})")

        self._case_spend[case_id] = projected
        result = executor(prompt)
        self._append_ledger(case_id, trace_id, agent_id, route_id, route["model_version"], route["region"], "OK", route["cost_usd"])
        return result

    def invoke_tool(
        self,
        *,
        case_id: str,
        trace_id: str,
        agent_id: str,
        tool_name: str,
        egress_target: str | None = None,
    ) -> dict[str, Any]:
        if agent_id not in self.registry:
            raise GatewayRefusal(f"Unregistered agent: {agent_id}")
        ident = self.registry[agent_id]
        if tool_name not in ident.permitted_tools:
            raise GatewayRefusal(f"Agent {agent_id} lacks scope for tool {tool_name}")
        if egress_target and egress_target != "licensed-media-proxy.internal":
            self.policy_denials.append(
                {
                    "violation_id": f"vpcsc-{len(self.policy_denials)+1:04d}",
                    "reason": "EGRESS_PROXY_ALLOWLIST_DENIED",
                    "agent_id": agent_id,
                    "target": egress_target,
                }
            )
            raise PerimeterViolation(f"Direct egress denied for {agent_id} -> {egress_target}")
        self.record_span(trace_id, case_id, f"tool:{tool_name}", ident.service_account, "R0", "OK", f"target={egress_target or 'internal'}")
        return {"tool": tool_name, "status": "OK"}

    def record_human_review(
        self,
        *,
        case_id: str,
        trace_id: str,
        reviewer_id: str,
        displayed_evidence: str,
        screen_version: str,
        disposition: str,
        approved: bool,
    ) -> ReviewRecord:
        ev_hash = hashlib.sha256(displayed_evidence.encode("utf-8")).hexdigest()
        rec = ReviewRecord(
            case_id=case_id,
            reviewer_id=reviewer_id,
            displayed_evidence_hash=ev_hash,
            screen_version=screen_version,
            disposition=disposition,
            approved=approved,
            timestamp_ms=int(time.time() * 1000),
        )
        self.review_records[case_id] = rec
        self.record_span(
            trace_id,
            case_id,
            "human_review",
            reviewer_id,
            "HUMAN",
            "APPROVED" if approved else "RETURNED",
            f"disposition={disposition};evidence_hash={ev_hash[:12]}",
        )
        return rec

    def dispatch_customer_letter(
        self,
        *,
        case_id: str,
        trace_id: str,
        idempotency_key: str,
        template_id: str,
        notice_acknowledged: bool,
    ) -> dict[str, Any]:
        # Deterministic pre-send gate: check review record & approval
        rec = self.review_records.get(case_id)
        if rec is None or not rec.approved or not rec.displayed_evidence_hash:
            self.record_span(trace_id, case_id, "mail.send", "svc-mail-send@halcyon.internal", "RULE", "REFUSED", "missing_human_approval")
            raise ApprovalRequiredError(f"Refused mail.send for {case_id}: no recorded human approval with display hash")
        if not notice_acknowledged:
            self.record_span(trace_id, case_id, "mail.send", "svc-mail-send@halcyon.internal", "RULE", "RETURNED", "notice_omitted")
            raise ApprovalRequiredError(f"Refused mail.send for {case_id}: customer notice not acknowledged")

        # Business-key idempotency check
        if idempotency_key in self.dispatches:
            existing = self.dispatches[idempotency_key]
            self.record_span(trace_id, case_id, "mail.send", "svc-mail-send@halcyon.internal", "RULE", "IDEMPOTENT_HIT", existing["receipt_id"])
            return {**existing, "deduplicated": True}

        receipt = {
            "receipt_id": f"rcpt-{len(self.dispatches)+1:05d}",
            "case_id": case_id,
            "idempotency_key": idempotency_key,
            "template_id": template_id,
            "approved_by": rec.reviewer_id,
            "evidence_hash": rec.displayed_evidence_hash,
            "deduplicated": False,
        }
        self.dispatches[idempotency_key] = receipt
        self.record_span(trace_id, case_id, "mail.send", "svc-mail-send@halcyon.internal", "RULE", "SENT", receipt["receipt_id"])
        return receipt

    def export_evidence_pack(self) -> dict[str, Any]:
        return {
            "ledger_entries": len(self.ledger),
            "ledger_chain_valid": self.verify_ledger_chain(),
            "regions_seen": sorted({e.region for e in self.ledger}),
            "policy_denials": self.policy_denials,
            "dispatches": len(self.dispatches),
            "unapproved_dispatches": sum(
                1 for d in self.dispatches.values() if d["case_id"] not in self.review_records or not self.review_records[d["case_id"]].approved
            ),
            "traces_recorded": len(self.traces),
        }
