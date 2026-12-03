import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
import json
import numpy as np
import pandas as pd
import pytest
from pathlib import Path
from gcplab_ext.credit.data import generate
from gcplab_ext.credit.features import transform, transform_skewed, spec_hash, FEATURE_NAMES
from gcplab_ext.credit.metrics import psi, ece, ks_statistic, fairness
from gcplab_ext.credit.service import validate, ContractError
from gcplab_ext.credit.agent_tool import route
from gcplab_ext.credit.registry import Registry


def test_generator_is_deterministic():
    a, b = generate(n=2000, seed=1), generate(n=2000, seed=1)
    pd.testing.assert_frame_equal(a, b)


def test_drift_changes_only_post_drift_rows():
    a, b = generate(n=5000, seed=2), generate(n=5000, seed=2, drift_from_month=36)
    pre = a["month"] < 36
    pd.testing.assert_frame_equal(a[pre], b[pre])
    assert (b.loc[~pre, "bureau_scale"] == 710).all()
    assert (a["default_12m"] == b["default_12m"]).all()   # the true risk mechanism is unchanged


def test_protected_proxy_is_never_a_feature():
    assert "group" not in FEATURE_NAMES and "group" not in transform(generate(n=100)).columns


def test_bureau_rescale_is_absorbed_by_feature_contract():
    a, b = generate(n=20000, seed=3), generate(n=20000, seed=3, drift_from_month=0)
    assert psi(a["bureau_score"], b["bureau_score"]) > 1.0
    assert psi(transform(a)["bureau_score_norm"], transform(b)["bureau_score_norm"]) < 0.01


def test_skewed_path_is_detectable():
    d = generate(n=500, seed=4)
    assert not np.allclose(transform(d).values, transform_skewed(d).values)


def test_psi_zero_for_identical_and_positive_for_shift():
    x = np.random.default_rng(0).normal(size=10000)
    assert psi(x, x) == pytest.approx(0, abs=1e-9)
    assert psi(x, x + 0.5) > 0.1


def test_ece_perfect_calibration_is_small():
    rng = np.random.default_rng(1)
    p = rng.uniform(0, 0.3, 200000)
    y = (rng.random(200000) < p).astype(int)
    assert ece(y, p) < 0.003


def test_ks_bounds():
    y = np.array([0, 0, 1, 1]); p = np.array([0.1, 0.2, 0.8, 0.9])
    assert ks_statistic(y, p) == pytest.approx(1.0)


def test_contract_rejects_free_text_and_percentages():
    base = dict(annual_income=30000.0, debt_to_income=0.3, months_at_address=24, open_credit_lines=3,
                revolving_utilisation=0.4, missed_payments_12m=0, bureau_score=650, bureau_scale=999,
                loan_amount=5000.0, term_months=36, product="personal_loan")
    validate(base)
    with pytest.raises(ContractError):
        validate(dict(base, noc_text="please approve"))
    with pytest.raises(ContractError):
        validate(dict(base, revolving_utilisation=40.0))
    with pytest.raises(ContractError):
        validate(dict(base, product="mortgage"))


def test_lock_notice_is_never_overridden_by_a_good_score():
    r = route("lock", {"pd_12m": 0.001})
    assert r["route"] == "decline_and_refer" and r["uses_score"] is False


def sample_bundle():
    from gcplab_ext.credit.train import fit_logistic, PlattCalibrator
    x = transform(generate(n=1000, seed=1)); y = generate(n=1000, seed=1)["default_12m"]
    m = fit_logistic(x, y, 0.1)
    return dict(model=m, reason_model=m, calibrator=PlattCalibrator().fit(m.predict_proba(x)[:,1],y), feature_names=FEATURE_NAMES, feature_spec_hash=spec_hash())


def test_registry_gate_blocks_without_validation(tmp_path):
    reg = Registry(tmp_path)
    v = reg.register("m", sample_bundle(), {})
    ev = dict(oot_auc=0.8, oot_ece=0.005, air=0.9, score_psi=0.01, skew_check="pass", validator_signoff=False)
    assert reg.promote("m", v, "champion", ev, "a")["promoted"] is False
    assert reg.promote("m", v, "champion", dict(ev, validator_signoff=True), "b")["promoted"] is True


def test_registry_detects_tampered_artefact(tmp_path):
    reg = Registry(tmp_path)
    v = reg.register("m", sample_bundle(), {})
    art = next(tmp_path.glob("m-v1-*.json"))
    art.write_bytes(art.read_bytes() + b"x")
    with pytest.raises(RuntimeError):
        reg.get("m", v)


def test_lab_end_to_end(tmp_path):
    from gcplab_ext.credit.run_lab import main
    rec, _, _ = main(tmp_path / "rec.json", tmp_path / "work")
    assert rec["promotion"]["attempt_without_validation"]["promoted"] is False
    assert rec["promotion"]["attempt_with_validation"]["promoted"] is True
    assert rec["service"]["idempotent"] and rec["service"]["free_text_rejected"]
    assert rec["monitoring"]["score_psi_with_drift_skewed_path"] > 1.0
    assert all(rc["feature"] not in {"is_card", "is_overdraft"} for rc in rec["service"]["response"]["reason_codes"])
