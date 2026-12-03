"""Discrimination, calibration, stability and fairness metrics, written out in full."""
from __future__ import annotations
import numpy as np
from sklearn.metrics import roc_auc_score, log_loss, brier_score_loss


def ks_statistic(y: np.ndarray, p: np.ndarray) -> float:
    """Kolmogorov-Smirnov: max gap between the score CDFs of defaulters and non-defaulters."""
    order = np.argsort(p)
    y = np.asarray(y)[order]
    cum_bad = np.cumsum(y) / max(y.sum(), 1)
    cum_good = np.cumsum(1 - y) / max((1 - y).sum(), 1)
    return float(np.max(np.abs(cum_bad - cum_good)))


def ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    """Expected calibration error with equal-frequency bins: sum_b (n_b/N) |ybar_b - pbar_b|."""
    y, p = np.asarray(y), np.asarray(p)
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(total)


def calibration_table(y, p, bins: int = 10) -> list[dict]:
    y, p = np.asarray(y), np.asarray(p)
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    return [{"bin": b + 1, "n": int((idx == b).sum()),
             "mean_pd": round(float(p[idx == b].mean()), 4),
             "observed_rate": round(float(y[idx == b].mean()), 4)} for b in range(bins) if (idx == b).any()]


def summary(y, p) -> dict:
    auc = roc_auc_score(y, p)
    return {"n": int(len(y)), "default_rate": round(float(np.mean(y)), 4),
            "auc": round(float(auc), 4), "gini": round(float(2 * auc - 1), 4),
            "ks": round(ks_statistic(y, p), 4),
            "brier": round(float(brier_score_loss(y, p)), 5),
            "log_loss": round(float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))), 5),
            "ece": round(ece(y, p), 5),
            "mean_pd": round(float(np.mean(p)), 4)}


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population stability index over baseline deciles: sum (a-e) ln(a/e)."""
    expected, actual = np.asarray(expected, float), np.asarray(actual, float)
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-6, None), np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))


def jensen_shannon(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Jensen-Shannon divergence (natural log) on baseline-decile histograms."""
    expected, actual = np.asarray(expected, float), np.asarray(actual, float)
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.clip(np.histogram(expected, edges)[0] / len(expected), 1e-12, None)
    a = np.clip(np.histogram(actual, edges)[0] / len(actual), 1e-12, None)
    m = (e + a) / 2
    return float(0.5 * np.sum(e * np.log(e / m)) + 0.5 * np.sum(a * np.log(a / m)))


def fairness(y, p, group, cutoff: float) -> dict:
    """Approval = PD below cutoff. Adverse impact ratio and equal-opportunity gap.

    Equal opportunity here: among applicants who did NOT default (the 'deserving'
    outcome for an approval), the approval rate should be similar across groups.
    """
    y, p, g = np.asarray(y), np.asarray(p), np.asarray(group)
    out = {}
    for k in sorted(set(g)):
        m = g == k
        approve = p[m] < cutoff
        good = y[m] == 0
        out[k] = {"n": int(m.sum()), "approval_rate": round(float(approve.mean()), 4),
                  "approval_rate_non_defaulters": round(float(approve[good].mean()), 4),
                  "observed_default_rate": round(float(y[m].mean()), 4),
                  "mean_pd": round(float(p[m].mean()), 4)}
    rates = [v["approval_rate"] for v in out.values()]
    tprs = [v["approval_rate_non_defaulters"] for v in out.values()]
    out["adverse_impact_ratio"] = round(min(rates) / max(rates), 4)
    out["equal_opportunity_gap"] = round(max(tprs) - min(tprs), 4)
    # Calibration within group: a calibrated model should have mean PD ~ observed rate per group.
    out["calibration_gap_by_group"] = {k: round(out[k]["mean_pd"] - out[k]["observed_default_rate"], 4)
                                       for k in sorted(set(g))}
    return out
