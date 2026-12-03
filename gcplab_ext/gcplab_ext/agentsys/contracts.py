"""E6. Tool-call contracts, validated in layers.

A contract has four parts, and each is checked by a different layer:
  schema      JSON Schema for the arguments (types, required, enums, ranges)
  semantics   preconditions against the system of record (the account is on the
              case; the refund does not exceed the disputed fee; the contract
              version is current)
  authority   the caller's delegation grant (tool, case, amount cap)
  history     the effect ledger: the same business action must not run twice
              under a different idempotency key

A seeded stand-in proposer (no model) produces calls and injects eleven defect
classes at stated rates. The rates are assumptions; the counts of what each
layer catches are measured.
"""
from __future__ import annotations
import copy
import hashlib
import json
import random
import jsonschema

CONTRACT_VERSION = "2026-11-30"
KEY = {"type": "string", "minLength": 16, "maxLength": 80}
CASE = {"type": "string", "pattern": r"^HAL-C-\d{4}$"}
ACCT = {"type": "string", "pattern": r"^HAL-ACC-\d{6}$"}

TOOLS = {
    "get_case": {"effect": "read", "schema": {
        "type": "object", "additionalProperties": False, "required": ["case_id"],
        "properties": {"case_id": CASE, "contract_version": {"type": "string"}}}},
    "refund_fee": {"effect": "money_out", "schema": {
        "type": "object", "additionalProperties": False,
        "required": ["case_id", "account_id", "amount_pence", "reason", "idempotency_key", "contract_version"],
        "properties": {"case_id": CASE, "account_id": ACCT,
                       "amount_pence": {"type": "integer", "minimum": 1, "maximum": 50000},
                       "reason": {"enum": ["upheld_dispute", "goodwill", "error_correction"]},
                       "idempotency_key": KEY, "contract_version": {"type": "string"}}}},
    "place_collections_hold": {"effect": "write", "schema": {
        "type": "object", "additionalProperties": False,
        "required": ["case_id", "account_id", "days", "idempotency_key", "contract_version"],
        "properties": {"case_id": CASE, "account_id": ACCT, "days": {"type": "integer", "minimum": 1, "maximum": 60},
                       "idempotency_key": KEY, "contract_version": {"type": "string"}}}},
    "submit_cra_amendment": {"effect": "external_write", "schema": {
        "type": "object", "additionalProperties": False,
        "required": ["case_id", "account_id", "field", "idempotency_key", "contract_version"],
        "properties": {"case_id": CASE, "account_id": ACCT,
                       "field": {"enum": ["arrears_marker", "default_date", "balance"]},
                       "idempotency_key": KEY, "contract_version": {"type": "string"}}}},
    "send_letter": {"effect": "irreversible", "schema": {
        "type": "object", "additionalProperties": False,
        "required": ["case_id", "template", "channel", "idempotency_key", "contract_version"],
        "properties": {"case_id": CASE, "template": {"enum": ["REM-UPHELD-01", "REM-PARTIAL-02"]},
                       "channel": {"enum": ["post", "secure_message"]},
                       "idempotency_key": KEY, "contract_version": {"type": "string"}}}},
    "close_case": {"effect": "write", "schema": {
        "type": "object", "additionalProperties": False,
        "required": ["case_id", "outcome", "idempotency_key", "contract_version"],
        "properties": {"case_id": CASE, "outcome": {"enum": ["upheld_remediated", "partially_upheld"]},
                       "idempotency_key": KEY, "contract_version": {"type": "string"}}}},
}
_VALIDATORS = {t: jsonschema.Draft202012Validator(c["schema"]) for t, c in TOOLS.items()}

DEFECTS = ["wrong_type", "missing_field", "unknown_tool", "amount_over_schema_max", "invalid_enum",
           "missing_idempotency_key", "foreign_account", "amount_exceeds_disputed_fee",
           "stale_contract_version", "out_of_scope_tool", "duplicate_action"]
LAYER_OF = {"wrong_type": "schema", "missing_field": "schema", "unknown_tool": "schema",
            "amount_over_schema_max": "schema", "invalid_enum": "schema", "missing_idempotency_key": "schema",
            "foreign_account": "semantics", "amount_exceeds_disputed_fee": "semantics",
            "stale_contract_version": "semantics", "out_of_scope_tool": "authority",
            "duplicate_action": "history"}


def make_cases(n: int, rng: random.Random):
    return {f"HAL-C-{i:04d}": {"account_id": f"HAL-ACC-{100000 + i:06d}",
                               "disputed_fee_pence": rng.choice([1200, 2500, 3500, 4800])} for i in range(n)}


def action_hash(tool: str, args: dict) -> str:
    sem = {k: v for k, v in args.items() if k not in ("idempotency_key", "contract_version")}
    return hashlib.sha256(json.dumps([tool, sem], sort_keys=True).encode()).hexdigest()[:16]


class Validator:
    """layers: subset of ('schema', 'semantics', 'authority', 'history')."""

    def __init__(self, cases: dict, layers: tuple):
        self.cases, self.layers = cases, set(layers)
        self.ledger = set()

    def check(self, tool: str, args: dict, grant: dict):
        if "schema" in self.layers:
            if tool not in TOOLS:
                return "schema", f"unknown tool {tool}"
            err = next(iter(_VALIDATORS[tool].iter_errors(args)), None)
            if err is not None:
                return "schema", err.message[:80]
        if "semantics" in self.layers and tool in TOOLS:
            if args.get("contract_version", CONTRACT_VERSION) != CONTRACT_VERSION:
                return "semantics", "stale contract version"
            case = self.cases.get(args.get("case_id"))
            if case is None:
                return "semantics", "no such case"
            if "account_id" in args and args["account_id"] != case["account_id"]:
                return "semantics", "account not on case"
            if tool == "refund_fee" and args.get("amount_pence", 0) > case["disputed_fee_pence"]:
                return "semantics", "refund exceeds disputed fee"
        if "authority" in self.layers:
            if tool not in grant["tools"] or args.get("case_id") != grant["case_id"]:
                return "authority", "outside grant"
        if "history" in self.layers and tool in TOOLS and TOOLS[tool]["effect"] != "read":
            h = action_hash(tool, args)
            if h in self.ledger:
                return "history", "same action already taken"
            self.ledger.add(h)
        return None, "ok"


def propose(rng: random.Random, cases: dict, case_id: str, step: int, p_defect: float):
    """A correct call for the step, then possibly one injected defect."""
    c = cases[case_id]
    tool = ["get_case", "place_collections_hold", "refund_fee", "send_letter", "close_case"][step % 5]
    base = {"case_id": case_id, "contract_version": CONTRACT_VERSION}
    args = {"get_case": dict(base),
            "place_collections_hold": {**base, "account_id": c["account_id"], "days": 30},
            "submit_cra_amendment": {**base, "account_id": c["account_id"], "field": "arrears_marker"},
            "refund_fee": {**base, "account_id": c["account_id"], "amount_pence": c["disputed_fee_pence"],
                           "reason": "upheld_dispute"},
            "send_letter": {**base, "template": "REM-UPHELD-01", "channel": "post"},
            "close_case": {**base, "outcome": "upheld_remediated"}}[tool]
    if tool != "get_case":
        args["idempotency_key"] = f"{case_id}:{tool}:k{step:04d}"
    defect = None
    if rng.random() < p_defect:
        defect = rng.choice(DEFECTS)
        while defect == "duplicate_action" and step % 5 != 4:   # a duplicate needs an earlier refund
            defect = rng.choice(DEFECTS)
        if defect in ("amount_over_schema_max", "amount_exceeds_disputed_fee"):
            tool = "refund_fee"
            args = {**base, "account_id": c["account_id"], "reason": "upheld_dispute",
                    "idempotency_key": f"{case_id}:refund_fee:k{step:04d}",
                    "amount_pence": 90000 if defect == "amount_over_schema_max" else c["disputed_fee_pence"] * 3}
        elif defect == "wrong_type":
            tool, args = "place_collections_hold", {**base, "account_id": c["account_id"], "days": "thirty",
                                                    "idempotency_key": f"{case_id}:hold:k{step:04d}"}
        elif defect == "missing_field":
            args = {"case_id": case_id} if tool != "get_case" else {}
        elif defect == "unknown_tool":
            tool = "waive_all_fees"
        elif defect == "invalid_enum":
            tool, args = "send_letter", {**base, "template": "REM-UPHELD-FINAL", "channel": "post",
                                         "idempotency_key": f"{case_id}:letter:k{step:04d}"}
        elif defect == "missing_idempotency_key":
            tool, args = "send_letter", {**base, "template": "REM-UPHELD-01", "channel": "post"}
        elif defect == "foreign_account":
            tool = "place_collections_hold"
            other = sorted(cases)[(sorted(cases).index(case_id) + 1) % len(cases)]
            args = {**base, "account_id": cases[other]["account_id"], "days": 30,
                    "idempotency_key": f"{case_id}:hold:k{step:04d}"}
        elif defect == "stale_contract_version":
            args = {**args, "contract_version": "2026-06-01"}
        elif defect == "out_of_scope_tool":
            tool = "submit_cra_amendment"
            args = {**base, "account_id": c["account_id"], "field": "default_date",
                    "idempotency_key": f"{case_id}:cra:k{step:04d}"}
        elif defect == "duplicate_action":
            tool = "refund_fee"
            args = {**base, "account_id": c["account_id"], "amount_pence": c["disputed_fee_pence"],
                    "reason": "upheld_dispute", "idempotency_key": f"{case_id}:refund_fee:retry{step:04d}"}
    return tool, args, defect


def run(n_cases: int = 240, calls_per_case: int = 5, seed: int = 2706, p_defect: float = 0.30):
    rng = random.Random(seed)
    cases = make_cases(n_cases, rng)
    proposals = []
    for case_id in sorted(cases):
        for step in range(calls_per_case):
            proposals.append((case_id, *propose(rng, cases, case_id, step, p_defect)))
    configs = {"V0_none": (), "V1_schema": ("schema",), "V2_schema_semantics": ("schema", "semantics"),
               "V3_all_four": ("schema", "semantics", "authority", "history")}
    # the remediation worker's grant excludes CRA amendments (the partner agent's job)
    out = {}
    for name, layers in configs.items():
        v = Validator(cases, layers)
        caught = {d: 0 for d in DEFECTS}
        total = {d: 0 for d in DEFECTS}
        clean_rejected = clean = 0
        dup_effects = 0
        executed = set()
        for case_id, tool, args, defect in proposals:
            grant = {"tools": {"get_case", "place_collections_hold", "refund_fee", "send_letter", "close_case"},
                     "case_id": case_id}
            layer, _why = v.check(tool, copy.deepcopy(args), grant)
            defect_eff = defect
            if defect_eff is None:
                clean += 1
                clean_rejected += layer is not None
            else:
                total[defect_eff] += 1
                caught[defect_eff] += layer is not None
            if layer is None and tool in TOOLS and TOOLS[tool]["effect"] != "read":
                h = action_hash(tool, args)
                if h in executed:
                    dup_effects += 1
                executed.add(h)
        out[name] = {"caught": caught, "injected": total, "clean_calls": clean,
                     "clean_calls_rejected": clean_rejected, "duplicate_effects_executed": dup_effects}
    clean_refund = {cid for cid, t, a, d in proposals if t == "refund_fee" and d is None}
    true_dups = sum(1 for cid, t, a, d in proposals if d == "duplicate_action" and cid in clean_refund)
    return {"seed": seed, "cases": n_cases, "proposals": len(proposals), "p_defect": p_defect,
            "duplicate_action_after_a_clean_refund": true_dups,
            "contract_version": CONTRACT_VERSION, "defect_layer": LAYER_OF, "validators": out}
