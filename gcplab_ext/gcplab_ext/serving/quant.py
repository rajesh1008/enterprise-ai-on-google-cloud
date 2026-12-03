"""Weight quantisation round-trip error on SYNTHETIC weights (numpy only).

Shows why group size matters: a single scale per row is dominated by outliers;
smaller groups give each block its own scale. The weights are random with a few
injected outliers, which mimics the heavy tails reported for transformer weights.
These numbers say nothing about the task accuracy of any real quantised model;
that has to be measured with the model's own evaluation set (Chapter 30).
"""
from __future__ import annotations

import numpy as np


def synthetic_weights(rows: int = 256, cols: int = 1024, outlier_frac: float = 0.001, seed: int = 3):
    rng = np.random.default_rng(seed)
    w = rng.normal(0, 0.02, (rows, cols)).astype(np.float32)
    k = max(1, int(outlier_frac * w.size))
    idx = rng.choice(w.size, k, replace=False)
    w.flat[idx] = rng.normal(0, 0.5, k)
    return w


def quantise(w: np.ndarray, bits: int, group: int | None):
    """Symmetric round-to-nearest. ``group=None`` means one scale per row."""
    qmax = 2 ** (bits - 1) - 1
    rows, cols = w.shape
    g = cols if group is None else group
    assert cols % g == 0
    blocks = w.reshape(rows, cols // g, g)
    scale = np.abs(blocks).max(axis=2, keepdims=True) / qmax
    scale[scale == 0] = 1.0
    q = np.clip(np.round(blocks / scale), -qmax - 1, qmax)
    return (q * scale).reshape(rows, cols)


def error_report(w: np.ndarray, configs=((8, None), (8, 128), (4, None), (4, 128), (4, 32))):
    out = []
    x = np.random.default_rng(5).normal(0, 1, (64, w.shape[1])).astype(np.float32)
    ref = x @ w.T
    for bits, group in configs:
        wq = quantise(w, bits, group)
        rel_w = float(np.linalg.norm(w - wq) / np.linalg.norm(w))
        y = x @ wq.T
        rel_y = float(np.linalg.norm(ref - y) / np.linalg.norm(ref))
        # storage: bits per weight plus a 16-bit scale per group
        g = w.shape[1] if group is None else group
        bpw = bits + 16 / g
        out.append({"bits": bits, "group": group or "row", "rel_weight_err": round(rel_w, 4),
                    "rel_output_err": round(rel_y, 4), "bits_per_weight": round(bpw, 3)})
    return out
