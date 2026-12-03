import json
from pathlib import Path
from gcplab_ext.adapt.compare import mcnemar_exact, wilson, contamination, main
from gcplab_ext.adapt.trainset import build
from gcplab_ext.adapt.gemini_arms import to_sft_jsonl

FIX = Path(__file__).parents[1] / "gcplab_ext" / "adapt" / "fixtures"


def test_mcnemar_symmetry_and_bounds():
    a = [True] * 10 + [False] * 5
    b = [True] * 5 + [False] * 10
    r = mcnemar_exact(a, b)
    assert r["a_only"] == 5 and r["b_only"] == 0 and 0 < r["p_value"] <= 1


def test_wilson_contains_point_estimate():
    lo, hi = wilson(40, 52)
    assert lo < 40 / 52 < hi


def test_clean_training_set_is_not_contaminated():
    ev = json.loads((FIX / "noc_cases.json").read_text())
    assert contamination(build(), ev)["items_over_50pct"] == 0
    assert contamination(build(contaminated=True, eval_path=FIX / "noc_cases.json"), ev)["items_over_50pct"] > 40


def test_sft_jsonl_shape(tmp_path):
    n = to_sft_jsonl(build(n_per_class=2), tmp_path / "t.jsonl")
    line = json.loads((tmp_path / "t.jsonl").read_text().splitlines()[0])
    assert n == 8 and [c["role"] for c in line["contents"]] == ["user", "model"]


def test_compare_runs_and_rules_overfit_fixture(tmp_path):
    r = main(tmp_path / "r.json")
    assert r["results"]["fixture_52"]["R_rules"]["accuracy"] > r["results"]["fresh_40"]["R_rules"]["accuracy"]
