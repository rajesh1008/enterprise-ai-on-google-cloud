import json
import re
from pathlib import Path

import numpy as np
import pytest
import yaml

from gcplab_ext.serving import batching, capacity, quant, routing, specdec
from gcplab_ext.serving.accelerators import CATALOGUE
from gcplab_ext.serving.memory import (LayerGroup, ModelSpec, fit, gemma4_specs, kv_bytes_per_sequence,
                                       naive_kv_bytes_per_sequence, weight_bytes)

ROOT = Path(__file__).parents[1]


def test_kv_formula_by_hand():
    # one full layer, 8 KV heads of 128, bf16: 2*8*128*2 = 4096 bytes per token
    s = ModelSpec("toy", 1e9, (LayerGroup(1, 8, 128),), 4096)
    assert kv_bytes_per_sequence(s, 1000) == 4096 * 1000


def test_sliding_window_caps_cache():
    s = ModelSpec("toy", 1e9, (LayerGroup(4, 8, 128, window=512),), 4096)
    assert kv_bytes_per_sequence(s, 4096) == kv_bytes_per_sequence(s, 512)


def test_gemma4_31b_config_shape_and_kv():
    s = gemma4_specs()["gemma-4-31B-it"]
    slide, full = s.groups
    assert (slide.n_layers, slide.kv_heads, slide.head_dim, slide.window) == (50, 16, 256, 1024)
    assert (full.n_layers, full.kv_heads, full.head_dim, full.k_eq_v) == (10, 4, 512, True)
    # hand calculation at 8k context: 50*2*16*256*2*1024 + 10*2*4*512*2*8192
    assert kv_bytes_per_sequence(s, 8192) == 50 * 2 * 16 * 256 * 2 * 1024 + 10 * 2 * 4 * 512 * 2 * 8192
    assert naive_kv_bytes_per_sequence(s, 32768) > 8 * kv_bytes_per_sequence(s, 32768)
    assert kv_bytes_per_sequence(s, 32768, share_k_v=True) < kv_bytes_per_sequence(s, 32768)


def test_fit_monotonic_and_l4_cannot_hold_31b():
    s = gemma4_specs()["gemma-4-31B-it"]
    assert not fit(s, "l4", context=8192).fits
    a = fit(s, "h200", context=8192).max_sequences
    b = fit(s, "h200", context=32768).max_sequences
    c = fit(s, "h200", context=8192, weight_dtype="fp8").max_sequences
    assert a > b and c > a


def test_moe_decode_bound_uses_active_params():
    s = gemma4_specs()["gemma-4-26B-A4B-it"]
    f = fit(s, "h100", context=8192)
    dense_read = weight_bytes(s) + f.kv_per_seq_bytes
    assert f.decode_bound_tokens_per_s_per_seq > CATALOGUE["h100"].bandwidth_bytes_per_s / dense_read


def test_continuous_beats_static_under_load():
    w = batching.Workload(arrival_rate_per_s=1.5)
    st, co = batching.simulate("static", w), batching.simulate("continuous", w)
    assert co["throughput_tokens_per_s"] > st["throughput_tokens_per_s"]
    assert co["ttft_p95_s"] < st["ttft_p95_s"]
    assert batching.simulate("continuous", w) == co  # deterministic


@pytest.mark.parametrize("alpha,gamma", [(0.6, 4), (0.8, 5), (0.9, 8)])
def test_specdec_closed_form_matches_monte_carlo(alpha, gamma):
    assert abs(specdec.expected_tokens(alpha, gamma) - specdec.monte_carlo(alpha, gamma)) < 0.03


def test_specdec_limits():
    assert specdec.expected_tokens(0.0, 5) == 1.0
    assert specdec.expected_tokens(1.0, 5) == 6.0
    assert specdec.speedup(0.0, 3, 0.1) < 1.0  # a useless draft makes things slower


def test_quant_group_size_reduces_error():
    r = {(x["bits"], x["group"]): x for x in quant.error_report(quant.synthetic_weights())}
    assert r[(4, 32)]["rel_weight_err"] < r[(4, 128)]["rel_weight_err"] < r[(4, "row")]["rel_weight_err"]
    assert r[(8, 128)]["rel_weight_err"] < r[(4, 128)]["rel_weight_err"]


def test_quant_exact_on_grid():
    w = np.array([[-1.0, 0.0, 0.5, 1.0]], dtype=np.float32)
    assert np.allclose(quant.quantise(w, 8, None), w, atol=1 / 127)


def test_routing_affinity_helps_and_spill_limits_hotspot():
    rr = routing.simulate("round_robin")
    pa = routing.simulate("prefix_affinity")
    ns = routing.simulate("prefix_affinity", spill_queue=10**9)
    assert pa["prefix_hit_rate"] > rr["prefix_hit_rate"]
    assert ns["load_max_over_mean"] > pa["load_max_over_mean"]


def test_capacity_break_even_and_replicas():
    p = capacity.Prices()
    be = capacity.break_even_utilisation(p)
    assert 0 < be < 1
    flat_high = [p.reserved_unit_tokens_per_s] * 24
    assert capacity.hourly_curve_cost(flat_high, 1, p)["total"] < capacity.hourly_curve_cost(flat_high, 0, p)["total"]
    assert capacity.replicas_needed(1.0, 400, 600, 0.6, n_plus=1) == 3


def test_static_manifests():
    files = sorted((ROOT / "gcp" / "serving").glob("*.yaml"))
    assert len(files) == 5
    for f in files:
        text = f.read_text()
        assert text.startswith("# NEEDS GCP AND GPUs"), f
        assert not re.search(r"(?i)(hf_[a-z0-9]{20,}|api[_-]?key\s*[:=]|password\s*[:=]|BEGIN PRIVATE KEY)", text)
        docs = [d for d in yaml.safe_load_all(text) if d]
        for d in docs:
            if d["kind"] == "Deployment":
                c = d["spec"]["template"]["spec"]["containers"][0]
                assert c["resources"]["requests"]["nvidia.com/gpu"] == c["resources"]["limits"]["nvidia.com/gpu"]
                ns = d["spec"]["template"]["spec"]["nodeSelector"]
                assert ns["topology.kubernetes.io/region"] == "europe-west2"
            if d["kind"] == "InferencePool":
                assert d["apiVersion"] == "inference.networking.k8s.io/v1"


def test_london_catalogue_matches_dated_docs():
    london = {k for k, a in CATALOGUE.items() if a.london_zones}
    assert london == {"l4", "rtx-pro-6000"}


def test_run_lab_output_is_labelled(tmp_path):
    from gcplab_ext.serving.run_lab import main
    r = main(tmp_path / "o.json")
    assert "not measured" in r["memory"]["label"]
    assert all("SIMULATION" in b["label"] for b in r["batching"])
    assert "HYPOTHETICAL" in r["capacity"]["label"]
    assert json.loads((tmp_path / "o.json").read_text()) == json.loads(json.dumps(r, sort_keys=True))
