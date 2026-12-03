"""One feature definition, used by training, batch scoring and online serving.

Training-serving skew is most often two implementations of the 'same' feature.
Here there is one function, `transform`, and a FEATURE_SPEC whose hash is stored
with the model. The serving path refuses to score if the hash differs.

`transform_skewed` is a deliberate failure injection: it reproduces a real class of
defect (a serving team reads utilisation as a percentage, not a fraction, and does
not normalise a rescaled bureau score).
"""
from __future__ import annotations
import hashlib
import json
import numpy as np
import pandas as pd

FEATURE_SPEC = {
    "version": "credit-features-1.0",
    "features": [
        ["log_income", "ln(max(annual_income, 1000))"],
        ["debt_to_income", "clip(debt_to_income, 0, 1)"],
        ["months_at_address_capped", "min(months_at_address, 240) / 12"],
        ["open_credit_lines", "min(open_credit_lines, 15)"],
        ["revolving_utilisation", "clip(revolving_utilisation, 0, 1)"],
        ["missed_payments_12m", "min(missed_payments_12m, 6)"],
        ["bureau_score_norm", "bureau_score / bureau_scale * 999 / 100  (scale-normalised)"],
        ["log_loan_amount", "ln(loan_amount)"],
        ["term_years", "term_months / 12"],
        ["is_card", "product == card"],
        ["is_overdraft", "product == overdraft"],
    ],
    "excluded_by_policy": ["group", "application_id", "month", "pd_true", "noc_text"],
}
FEATURE_NAMES = [f for f, _ in FEATURE_SPEC["features"]]


def spec_hash(spec: dict = FEATURE_SPEC) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]


def transform(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["log_income"] = np.log(np.maximum(df["annual_income"].astype(float), 1000.0))
    out["debt_to_income"] = df["debt_to_income"].clip(0, 1)
    out["months_at_address_capped"] = np.minimum(df["months_at_address"], 240) / 12
    out["open_credit_lines"] = np.minimum(df["open_credit_lines"], 15)
    out["revolving_utilisation"] = df["revolving_utilisation"].clip(0, 1)
    out["missed_payments_12m"] = np.minimum(df["missed_payments_12m"], 6)
    out["bureau_score_norm"] = df["bureau_score"] / df["bureau_scale"] * 999 / 100
    out["log_loan_amount"] = np.log(df["loan_amount"].astype(float))
    out["term_years"] = df["term_months"] / 12
    out["is_card"] = (df["product"] == "card").astype(float)
    out["is_overdraft"] = (df["product"] == "overdraft").astype(float)
    return out[FEATURE_NAMES].astype(float)


def transform_skewed(df: pd.DataFrame) -> pd.DataFrame:
    """Failure injection: a second implementation that drifted from the first."""
    out = transform(df)
    out["revolving_utilisation"] = df["revolving_utilisation"] * 100      # percent, not fraction
    out["bureau_score_norm"] = df["bureau_score"] / 100                   # ignores bureau_scale
    return out
