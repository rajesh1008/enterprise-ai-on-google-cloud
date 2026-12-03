"""Point-in-time credit features from account statement events, consistent with Chapter 5A.

Chapter 5A's model reads `missed_payments_12m` and `revolving_utilisation` from an application table. In a
bank those two values are computed from statement events in the core system, and the computation is where
leakage and training-serving skew enter. This module builds a synthetic statement history for each 5A
application such that the correct as-of computation reproduces 5A's values exactly, then computes the
features three ways:

  offline_pit   batch, as of each application's timestamp (what training must use);
  latest        batch, from the feature table as it stands on the extraction date (the classic leak);
  online        an event-driven processor that maintains state as statements arrive and answers at the
                moment of the application (what serving uses).

`online(..., window="statements")` is a deliberate skew: it keeps the last twelve statements rather than
the last 365 days, which differs only for accounts with missing statement months.
The feature definitions and spec hash are Chapter 5A's, imported, not copied.
"""
from __future__ import annotations
import calendar, collections, datetime as dt
import numpy as np, pandas as pd
from ..credit import data as cdata, features as cfeat

SEED = 3102
EXTRACTION_MONTH = 46          # 2026-11, the last closed month before 1 December 2026
WINDOW_DAYS = 365


def month_end(m: int) -> dt.date:
    y, mm = divmod(m, 12)
    y += cdata.START_YEAR
    return dt.date(y, mm + 1, calendar.monthrange(y, mm + 1)[1])


def app_date(m: int) -> dt.date:
    y, mm = divmod(m, 12)
    return dt.date(cdata.START_YEAR + y, mm + 1, 15)


def statements(apps: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    """Monthly statements from 24 months before to 12 months after each application (capped at the
    extraction month). Back-solved so the as-of computation equals 5A's recorded feature values."""
    rng = np.random.default_rng(seed)
    rows = []
    for a in apps.itertuples(index=False):
        m0, k = int(a.month), int(min(a.missed_payments_12m, 12))
        pre = list(range(-12, 0))
        gaps = set()
        if rng.random() < 0.12:                                  # a paused account: one or two missing months
            free = [m for m in range(-11, -1)]
            gaps = set(rng.choice(free, size=int(rng.integers(1, 3)), replace=False).tolist())
        present = [m for m in pre if m not in gaps]
        missed = set(rng.choice([m for m in present if m != -1] if k < len(present) else present,
                                size=k, replace=False).tolist()) if k else set()
        util = float(a.revolving_utilisation)
        last = min(12, EXTRACTION_MONTH - m0)
        for m in range(-24, last + 1):
            if m in gaps:
                continue
            if m < -12:
                miss = rng.random() < 0.12
                u = util
            elif m < 0:
                miss = m in missed
                u = util if m == -1 else float(np.clip(util + rng.normal(0, 0.06), 0, 1))
            else:                                                   # after the application: the future
                miss = rng.random() < (0.30 if a.default_12m else 0.05)
                u = float(np.clip(util + (0.015 * (m + 1) if a.default_12m else 0) + rng.normal(0, 0.08), 0, 1))
            if m < -12:
                u = float(np.clip(util + rng.normal(0, 0.08), 0, 1))
            rows.append((a.application_id, m0 + m, month_end(m0 + m), int(miss), round(u, 4)))
    return pd.DataFrame(rows, columns=["application_id", "stmt_month", "stmt_date", "missed", "utilisation"])


def offline_pit(apps: pd.DataFrame, st: pd.DataFrame) -> pd.DataFrame:
    """As of each application's timestamp: statements strictly before it, within 365 days."""
    s = st.merge(apps[["application_id", "month"]], on="application_id")
    s["as_of"] = s["month"].map(app_date)
    s = s[s["stmt_date"] < s["as_of"]]
    win = s[s["stmt_date"] >= s["as_of"] - pd.Timedelta(days=WINDOW_DAYS)]
    missed = win.groupby("application_id")["missed"].sum()
    util = s.sort_values("stmt_date").groupby("application_id")["utilisation"].last()
    return pd.DataFrame({"missed_payments_12m": missed, "revolving_utilisation": util}).reindex(apps["application_id"]).fillna(0)


def latest(apps: pd.DataFrame, st: pd.DataFrame) -> pd.DataFrame:
    """The leak: the feature table as it stands on the extraction date, joined to historical applications."""
    s = st[st["stmt_date"] <= month_end(EXTRACTION_MONTH)].sort_values("stmt_date")
    last12 = s.groupby("application_id").tail(12)
    missed = last12.groupby("application_id")["missed"].sum()
    util = s.groupby("application_id")["utilisation"].last()
    return pd.DataFrame({"missed_payments_12m": missed, "revolving_utilisation": util}).reindex(apps["application_id"]).fillna(0)


def online(apps: pd.DataFrame, st: pd.DataFrame, window: str = "days") -> pd.DataFrame:
    """Event-driven: replay statement and application events in time order; answer each application from
    state held at that moment. Statements dated on the application day are not yet posted."""
    evs = [(d, 1, r.application_id, r.missed, r.utilisation) for r, d in zip(st.itertuples(index=False), st["stmt_date"])]
    evs += [(app_date(int(m)), 0, aid, None, None) for aid, m in zip(apps["application_id"], apps["month"])]
    evs.sort(key=lambda e: (e[0], e[1]))                       # applications before same-day statements
    state: dict[str, collections.deque] = {}
    out = {}
    for d, kind, aid, miss, util in evs:
        q = state.setdefault(aid, collections.deque(maxlen=12 if window == "statements" else None))
        if kind == 1:
            q.append((d, miss, util)); continue
        if window == "days":
            while q and q[0][0] < d - dt.timedelta(days=WINDOW_DAYS):
                q.popleft()
            last_util = q[-1][2] if q else 0.0
        else:
            last_util = q[-1][2] if q else 0.0
        out[aid] = (sum(x[1] for x in q), last_util)
    df = pd.DataFrame.from_dict(out, orient="index", columns=["missed_payments_12m", "revolving_utilisation"])
    return df.reindex(apps["application_id"]).fillna(0)


def with_features(apps: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    out = apps.copy()
    out["missed_payments_12m"] = f["missed_payments_12m"].to_numpy().astype(int)
    out["revolving_utilisation"] = f["revolving_utilisation"].to_numpy()
    return out


def parity(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    ta, tb = cfeat.transform(a), cfeat.transform(b)
    diff = (ta - tb).abs()
    rows = int((diff.max(axis=1) > 1e-12).sum())
    return {"rows_compared": len(ta), "rows_differing": rows,
            "by_feature": {c: int((diff[c] > 1e-12).sum()) for c in cfeat.FEATURE_NAMES if (diff[c] > 1e-12).any()}}


def leakage_experiment(apps: pd.DataFrame, pit: pd.DataFrame, leaky: pd.DataFrame) -> dict:
    """Simulation on synthetic data: train on months 0-29 with leaky or point-in-time features, test on
    months 30-33. 'offline' scores the leaky model on leaky test features (what its validation report
    would show); 'serving' scores each model on point-in-time features (what it meets in production)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    A_pit, A_leak = with_features(apps, pit), with_features(apps, leaky)
    tr, te = apps["month"] <= 29, (apps["month"] >= 30) & (apps["month"] <= 33)
    y = apps["default_12m"].to_numpy()
    res = {}
    for name, A in (("point_in_time", A_pit), ("latest_snapshot", A_leak)):
        X = cfeat.transform(A).to_numpy()
        m = LogisticRegression(max_iter=2000, C=1.0).fit(X[tr.to_numpy()], y[tr.to_numpy()])
        Xs = cfeat.transform(A_pit).to_numpy()[te.to_numpy()]
        res[name] = {"validation_auc_as_reported": round(float(roc_auc_score(y[te.to_numpy()], m.predict_proba(X[te.to_numpy()])[:, 1])), 4),
                     "auc_on_serving_features": round(float(roc_auc_score(y[te.to_numpy()], m.predict_proba(Xs)[:, 1])), 4),
                     "coef_missed_payments_12m": round(float(m.coef_[0][cfeat.FEATURE_NAMES.index("missed_payments_12m")]), 4)}
    res["train_rows"], res["test_rows"] = int(tr.sum()), int(te.sum())
    return res


def run(n: int = 6000) -> dict:
    apps = cdata.generate(n=n)
    st = statements(apps)
    pit, leak = offline_pit(apps, st), latest(apps, st)
    on, on_skew = online(apps, st, "days"), online(apps, st, "statements")
    A5 = apps.copy()
    return {"applications": len(apps), "statements": len(st), "spec_version": cfeat.FEATURE_SPEC["version"],
            "spec_hash": cfeat.spec_hash(),
            "pit_vs_5A_table": parity(A5, with_features(apps, pit)),
            "online_vs_offline_pit": parity(with_features(apps, pit), with_features(apps, on)),
            "online_statement_window_vs_offline_pit": parity(with_features(apps, pit), with_features(apps, on_skew)),
            "latest_snapshot_vs_pit": parity(with_features(apps, pit), with_features(apps, leak)),
            "leakage_simulation": leakage_experiment(apps, pit, leak)}
