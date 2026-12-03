"""Run every Chapter 5C calculation and write runs/ch05c_serving_lab.json.

    python -m gcplab_ext.serving.run_lab
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from . import batching, capacity, quant, routing, specdec
from .accelerators import CATALOGUE
from .memory import GOOGLE_PUBLISHED_BF16_GB, fit, gemma4_specs, kv_bytes_per_sequence, naive_kv_bytes_per_sequence, weight_bytes

GB = 1e9


def memory_section():
    specs = gemma4_specs()
    rows = []
    for name, s in specs.items():
        for ctx in (8192, 32768, 131072):
            rows.append({
                "model": name, "context": ctx,
                "weights_bf16_GB": round(weight_bytes(s, "bf16") / GB, 1),
                "kv_per_seq_GB": round(kv_bytes_per_sequence(s, ctx) / GB, 3),
                "kv_per_seq_GB_if_k_eq_v_shared": round(kv_bytes_per_sequence(s, ctx, share_k_v=True) / GB, 3),
                "kv_per_seq_GB_naive_all_full_layers": round(naive_kv_bytes_per_sequence(s, ctx) / GB, 3),
            })
    fits = []
    for name in ("gemma-4-31B-it", "gemma-4-26B-A4B-it"):
        s = specs[name]
        for acc, n in (("l4", 1), ("l4", 4), ("rtx-pro-6000", 1), ("h100", 1), ("h200", 1), ("tpu-v6e", 4), ("tpu-v6e", 8)):
            for wd in ("bf16", "fp8"):
                f = fit(s, acc, n_devices=n, weight_dtype=wd, context=32768)
                d = asdict(f)
                d.update(model=name, london=bool(CATALOGUE[acc].london_zones))
                for k in ("usable_bytes", "weights_bytes", "kv_per_seq_bytes"):
                    d[k.replace("_bytes", "_GB")] = round(d.pop(k) / GB, 2)
                if d["decode_bound_tokens_per_s_per_seq"]:
                    d["decode_bound_tokens_per_s_per_seq"] = round(d["decode_bound_tokens_per_s_per_seq"], 1)
                fits.append(d)
    groups = {k: [asdict(g) for g in v.groups] for k, v in specs.items()}
    published = {k: {"google_published_bf16_GB": v, "weights_only_bf16_GB": round(weight_bytes(specs[k]) / GB, 1),
                     "weights_plus_20pct_GB": round(1.2 * weight_bytes(specs[k]) / GB, 1)}
                 for k, v in GOOGLE_PUBLISHED_BF16_GB.items()}
    s31 = specs["gemma-4-31B-it"]
    tf = fit(s31, "rtx-pro-6000", context=16384, utilisation=0.95)
    tutorial = {"source": "GKE tutorial 'Serve Gemma open models using GPUs on GKE with vLLM', read 1 Dec 2026",
                "tutorial_settings": {"gpu": "1 x RTX PRO 6000 (G4)", "dtype": "bfloat16", "max_model_len": 16384,
                                      "max_num_seqs": 16, "gpu_memory_utilization": 0.95},
                "calc_full_length_sequences_that_fit": tf.max_sequences,
                "calc_kv_per_full_sequence_GB": round(tf.kv_per_seq_bytes / GB, 2),
                "calc_free_for_kv_GB": round((tf.usable_bytes - tf.weights_bytes) / GB, 1),
                "reading": "max_num_seqs above the full-length fit relies on paged KV allocation and shorter real prompts"}
    return {"kv_table": rows, "tutorial_check": tutorial, "fits": fits, "layer_groups": groups, "published_comparison": published,
            "label": "ARITHMETIC from published configs and vendor specs; not measured"}


def specdec_section():
    grid = []
    for a in (0.5, 0.6, 0.7, 0.8, 0.9):
        for c in (0.05, 0.2):
            g, s = specdec.best_gamma(a, c)
            grid.append({"alpha": a, "draft_cost": c, "best_gamma": g, "speedup": round(s, 2),
                         "E_tokens_at_best": round(specdec.expected_tokens(a, g), 2)})
    mc = [{"alpha": a, "gamma": g, "closed_form": round(specdec.expected_tokens(a, g), 4),
           "monte_carlo": round(specdec.monte_carlo(a, g), 4)} for a, g in ((0.6, 4), (0.8, 5), (0.9, 8))]
    return {"grid": grid, "check": mc, "label": "ARITHMETIC; acceptance rates are inputs, not measurements"}


def capacity_section():
    p = capacity.Prices()
    be = capacity.break_even_utilisation(p)
    # Hypothetical weekday curve: quiet nights, two office peaks (tokens/s)
    day = [20, 15, 10, 10, 10, 15, 40, 120, 260, 300, 280, 240, 220, 260, 300, 280, 220, 150, 90, 60, 45, 35, 30, 25]
    curve = [capacity.hourly_curve_cost(day, u, p) for u in range(0, 8)]
    best = min(curve, key=lambda r: r["total"])
    return {"prices": p.__dict__, "break_even_utilisation": round(be, 3), "hourly_curve": day,
            "by_units": curve, "cheapest_units": best["units"],
            "replicas_example": capacity.replicas_needed(peak_rps=1.2, tokens_out_per_req=400,
                                                         tokens_per_s_per_replica=600, target_utilisation=0.6),
            "label": "HYPOTHETICAL prices and demand; not a quotation"}


def main(out: str | Path = Path(__file__).parents[2] / "runs" / "ch05c_serving_lab.json"):
    res = {
        "memory": memory_section(),
        "batching": [batching.simulate(p, batching.Workload(arrival_rate_per_s=lam))
                     for lam in (0.5, 1.0, 1.5, 2.0) for p in ("static", "continuous")],
        "specdec": specdec_section(),
        "quant": quant.error_report(quant.synthetic_weights()),
        "routing": [dict(routing.simulate(p, **kw), variant=v)
                    for v, kw in (("long_tail", {}), ("long_tail_no_spill", {"spill_queue": 10**9}),
                                  ("small_hot_set", {"zipf_a": 2.0, "n_cases": 20}),
                                  ("small_hot_set_no_spill", {"zipf_a": 2.0, "n_cases": 20, "spill_queue": 10**9}))
                    for p in ("round_robin", "prefix_affinity")],
        "capacity": capacity_section(),
    }
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(res, indent=1, sort_keys=True))
    return res


if __name__ == "__main__":
    r = main()
    print(json.dumps({k: (v if k != "memory" else "...") for k, v in r.items()}, indent=1)[:6000])
