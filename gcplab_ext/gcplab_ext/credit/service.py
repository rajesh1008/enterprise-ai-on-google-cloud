"""The deterministic scoring service the agents call.

Design rules (ADR-005A):
  * typed inputs only: no free text reaches the model, so a notice of correction or a
    prompt cannot change a probability of default;
  * the model version and feature-spec hash travel with every score;
  * the same request_id always returns the same response (idempotency), even if the
    champion alias moves mid-case, because the case pins the version it started with;
  * the service returns evidence (PD, band, reason codes); it does not decide.
"""
from __future__ import annotations
import hashlib
import json
import pandas as pd
from .features import transform, spec_hash

REQUIRED = {"annual_income": float, "debt_to_income": float, "months_at_address": int,
            "open_credit_lines": int, "revolving_utilisation": float, "missed_payments_12m": int,
            "bureau_score": int, "bureau_scale": int, "loan_amount": float, "term_months": int,
            "product": str}
BANDS = [(0.02, "A"), (0.05, "B"), (0.10, "C"), (0.20, "D"), (1.01, "E")]


class ContractError(ValueError):
    pass


def validate(payload: dict) -> dict:
    extra = set(payload) - set(REQUIRED)
    missing = set(REQUIRED) - set(payload)
    if missing:
        raise ContractError(f"missing fields: {sorted(missing)}")
    if extra:
        raise ContractError(f"unexpected fields rejected: {sorted(extra)}")
    clean = {}
    for k, t in REQUIRED.items():
        v = payload[k]
        if t is str:
            if v not in ("personal_loan", "card", "overdraft"):
                raise ContractError(f"{k} not in allowed set")
        elif isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ContractError(f"{k} must be numeric")
        clean[k] = v
    if not 0 <= clean["debt_to_income"] <= 1 or not 0 <= clean["revolving_utilisation"] <= 1:
        raise ContractError("ratios must be fractions in [0, 1]")
    if clean["bureau_scale"] not in (999, 710):
        raise ContractError("unknown bureau scale")
    return clean


class ScoringService:
    def __init__(self, registry, model_name: str):
        self.registry, self.model_name = registry, model_name
        self._responses: dict[str, dict] = {}

    def score(self, request_id: str, payload: dict, pinned_version: str | None = None) -> dict:
        if request_id in self._responses:
            return self._responses[request_id]
        clean = validate(payload)
        bundle, meta = self.registry.get(self.model_name, pinned_version or "champion")
        if bundle["feature_spec_hash"] != spec_hash():
            raise RuntimeError("feature spec mismatch: refusing to score")
        x = transform(pd.DataFrame([clean]))
        raw = float(bundle["model"].predict_proba(x)[:, 1][0])
        pd_cal = float(bundle["calibrator"].transform([raw])[0])
        band = next(b for t, b in BANDS if pd_cal < t)
        from .train import reason_codes
        resp = {"request_id": request_id, "pd_12m": round(pd_cal, 5), "band": band,
                "reason_codes": reason_codes(bundle["reason_model"], x) if bundle.get("reason_model") else [],
                "model": f"{self.model_name}:{meta['version']}", "model_sha256": meta["sha256"][:16],
                "feature_spec_hash": bundle["feature_spec_hash"],
                "input_digest": hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()[:16],
                "decision_authority": "none: evidence for the credit decision engine and the named reviewer"}
        self._responses[request_id] = resp
        return resp
