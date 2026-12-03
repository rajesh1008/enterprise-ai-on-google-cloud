"""Synthetic personal-loan applications with a known data-generating process.

The true log-odds of default are a fixed function of the applicant's features plus
noise. Because we know the truth, we can check whether calibration, drift and
fairness diagnostics behave as theory predicts. No real customer data is used.

Time matters: each application has a month index. Its 12-month default label only
"matures" twelve months after the application, which is what forces the temporal
split in train.py.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

PRODUCTS = ["personal_loan", "card", "overdraft"]
START_YEAR = 2023


def _month_label(m: int) -> str:
    y, mm = divmod(m, 12)
    return f"{START_YEAR + y}-{mm + 1:02d}"


def generate(n: int = 60_000, months: int = 42, seed: int = 20261201,
             drift_from_month: int | None = None) -> pd.DataFrame:
    """Return n synthetic applications spread over `months` months.

    If drift_from_month is set, applications from that month onwards experience two
    shifts used by the monitoring lab: (1) nominal income inflation of 9 per cent
    (a covariate shift that leaves the true risk mechanism unchanged) and (2) the
    bureau supplier rescales its score from a 0-999 to a 0-710 range (a definitional
    change: the same applicant receives a numerically different score).
    """
    rng = np.random.default_rng(seed)
    month = rng.integers(0, months, n)
    group = rng.choice(["A", "B"], size=n, p=[0.7, 0.3])  # synthetic protected-proxy, never a model input
    product = rng.choice(PRODUCTS, size=n, p=[0.5, 0.3, 0.2])

    # Group B has lower income on average (a structural difference), but the
    # true default mechanism is identical for both groups given the features.
    log_income = rng.normal(np.where(group == "A", 10.45, 10.30), 0.45)
    income = np.exp(log_income)                                   # annual GBP, illustrative
    dti = np.clip(rng.beta(2.2, 6.0, n) + 0.05 * (group == "B"), 0, 0.95)
    months_at_address = rng.gamma(2.0, 30.0, n).round()
    lines = rng.poisson(3.0, n)
    utilisation = np.clip(rng.beta(2.0, 3.5, n), 0, 1)
    missed_12m = rng.poisson(0.25 + 0.9 * utilisation * dti, n)
    latent_quality = rng.normal(0, 1, n)
    bureau = np.clip(620 + 120 * latent_quality - 40 * missed_12m - 60 * utilisation, 0, 999).round()
    loan_amount = np.clip(rng.lognormal(np.log(6000), 0.7, n), 500, 50_000).round(-1)
    term = rng.choice([12, 24, 36, 48, 60], size=n, p=[0.1, 0.25, 0.35, 0.15, 0.15])

    # True log-odds (the mechanism the model must learn). Scaled so the
    # portfolio default rate is about 6 per cent.
    z = (-3.45
         - 0.85 * (log_income - 10.4)
         + 3.1 * (dti - 0.27)
         - 0.0035 * (months_at_address - 60)
         + 0.55 * missed_12m
         + 1.4 * (utilisation - 0.36)
         - 0.62 * latent_quality
         + 0.18 * np.log(loan_amount / 6000)
         + 0.006 * (term - 36)
         + np.select([product == "card", product == "overdraft"], [0.15, 0.35], 0.0)
         + rng.normal(0, 0.35, n))
    pd_true = 1 / (1 + np.exp(-z))
    default = (rng.random(n) < pd_true).astype(int)

    df = pd.DataFrame({
        "application_id": [f"HAL-APP-{i:06d}" for i in range(n)],
        "month": month,
        "month_label": [_month_label(m) for m in month],
        "product": product,
        "annual_income": income.round(-1),
        "debt_to_income": dti.round(4),
        "months_at_address": months_at_address.astype(int),
        "open_credit_lines": lines.astype(int),
        "revolving_utilisation": utilisation.round(4),
        "missed_payments_12m": missed_12m.astype(int),
        "bureau_score": bureau.astype(int),
        "bureau_scale": 999,
        "loan_amount": loan_amount,
        "term_months": term.astype(int),
        "group": group,
        "pd_true": pd_true,
        "default_12m": default,
    })
    if drift_from_month is not None:
        m = df["month"] >= drift_from_month
        df.loc[m, "annual_income"] = (df.loc[m, "annual_income"] * 1.09).round(-1)
        df.loc[m, "bureau_score"] = (df.loc[m, "bureau_score"] * 710 / 999).round().astype(int)
        df.loc[m, "bureau_scale"] = 710
    return df.sort_values(["month", "application_id"]).reset_index(drop=True)
