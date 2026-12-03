"""Temporal split, two model families, a small deterministic search, and calibration.

Split (by application month, labels mature after 12 months):
  development  : months 0-17   (2023-01 .. 2024-06)
  validation   : months 18-23  (2024-07 .. 2024-12)  -> model selection + calibration
  out-of-time  : months 24-29  (2025-01 .. 2025-06)  -> the number we report
  unmatured    : months 30+    (2025-07 ..)          -> scored, never trained on
"""
from __future__ import annotations
import itertools
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from .features import transform, FEATURE_NAMES

SPLITS = {"development": (0, 17), "validation": (18, 23), "out_of_time": (24, 29)}


def split(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {k: df[(df["month"] >= a) & (df["month"] <= b)] for k, (a, b) in SPLITS.items()}


class PlattCalibrator:
    """Fit sigma(a * logit(p) + b) on held-out data (Platt scaling on the logit)."""
    def fit(self, p, y):
        z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
        self.lr = LogisticRegression(C=1e6, max_iter=1000).fit(z, y)
        return self

    def transform(self, p):
        z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
        return self.lr.predict_proba(z)[:, 1]


def fit_logistic(X, y, C):
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000)).fit(X, y)


def fit_gbm(X, y, lr, leaves, seed=7):
    # Monotonic constraints encode credit policy: more missed payments, higher DTI and
    # higher utilisation must never lower risk; more income and a higher bureau score must
    # never raise it. +1 = increasing in PD, -1 = decreasing, 0 = unconstrained.
    mono = {"log_income": -1, "debt_to_income": 1, "revolving_utilisation": 1,
            "missed_payments_12m": 1, "bureau_score_norm": -1}
    cst = [mono.get(f, 0) for f in FEATURE_NAMES]
    return HistGradientBoostingClassifier(learning_rate=lr, max_leaf_nodes=leaves, max_iter=300,
                                          l2_regularization=1.0, monotonic_cst=cst,
                                          early_stopping=True, validation_fraction=0.15,
                                          n_iter_no_change=20, random_state=seed).fit(X, y)


def search(dev: pd.DataFrame, val: pd.DataFrame) -> dict:
    Xd, yd = transform(dev), dev["default_12m"].values
    Xv, yv = transform(val), val["default_12m"].values
    trials = []
    for C in [0.01, 0.1, 1.0]:
        m = fit_logistic(Xd, yd, C)
        trials.append({"family": "logistic", "params": {"C": C}, "model": m,
                       "val_auc": roc_auc_score(yv, m.predict_proba(Xv)[:, 1])})
    for lr, leaves in itertools.product([0.05, 0.1], [15, 31]):
        m = fit_gbm(Xd, yd, lr, leaves)
        trials.append({"family": "gbm", "params": {"learning_rate": lr, "max_leaf_nodes": leaves},
                       "model": m, "val_auc": roc_auc_score(yv, m.predict_proba(Xv)[:, 1])})
    best = {}
    for fam in ["logistic", "gbm"]:
        best[fam] = max((t for t in trials if t["family"] == fam), key=lambda t: t["val_auc"])
    return {"trials": [{k: v for k, v in t.items() if k != "model"} for t in trials], "best": best}


# Product indicators describe what was applied for, not the applicant; they are not
# acceptable adverse-action reasons, so they are excluded from reason codes (not from the model).
REASON_EXCLUDE = {"is_card", "is_overdraft"}


def reason_codes(pipeline, x_row: pd.DataFrame, k: int = 3) -> list[dict]:
    """Logistic contributions relative to the training mean: beta_j * (x_j - mean_j) / sd_j.

    For a linear-in-logit model these contributions sum exactly to logit(p) - logit(p_at_mean),
    which is what makes them suitable as adverse-action reason codes.
    """
    scaler, lr = pipeline.named_steps["standardscaler"], pipeline.named_steps["logisticregression"]
    z = (x_row.values[0] - scaler.mean_) / scaler.scale_
    contrib = lr.coef_[0] * z
    order = np.argsort(-contrib)
    return [{"feature": FEATURE_NAMES[i], "logit_contribution": round(float(contrib[i]), 4)}
            for i in [j for j in order if FEATURE_NAMES[j] not in REASON_EXCLUDE][:k] if contrib[i] > 0]
