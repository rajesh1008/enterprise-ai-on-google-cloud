"""Speculative decoding arithmetic (Leviathan, Kalman and Matias, arXiv:2211.17192).

With a draft model proposing ``gamma`` tokens and a per-token acceptance rate
``alpha`` (assumed independent), the expected number of tokens produced per
target-model verification step is
    E = (1 - alpha**(gamma + 1)) / (1 - alpha)
The wall-clock speed-up also depends on the draft's cost ``c`` relative to one
target step:  speedup = E / (gamma * c + 1).
The Monte Carlo check below simulates the accept/reject process to confirm the
closed form. Acceptance rates are inputs; nothing here measures a real model.
"""
from __future__ import annotations

import numpy as np


def expected_tokens(alpha: float, gamma: int) -> float:
    if alpha >= 1:
        return gamma + 1.0
    return (1 - alpha ** (gamma + 1)) / (1 - alpha)


def speedup(alpha: float, gamma: int, c: float) -> float:
    return expected_tokens(alpha, gamma) / (gamma * c + 1)


def best_gamma(alpha: float, c: float, max_gamma: int = 12) -> tuple[int, float]:
    vals = [(g, speedup(alpha, g, c)) for g in range(1, max_gamma + 1)]
    return max(vals, key=lambda x: x[1])


def monte_carlo(alpha: float, gamma: int, steps: int = 200_000, seed: int = 11) -> float:
    rng = np.random.default_rng(seed)
    u = rng.random((steps, gamma)) < alpha
    # accepted prefix length, plus one token from the target (correction or bonus)
    first_reject = np.where(~u, np.arange(gamma), gamma).min(axis=1)
    return float((first_reject + 1).mean())
