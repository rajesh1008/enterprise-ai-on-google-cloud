"""Prefix-aware routing versus round robin: a SIMULATION of prefix-cache hit rates.

Requests share long prefixes (system prompt plus a per-case document bundle).
Each replica keeps an LRU cache of prefixes up to a byte budget. Round robin
spreads a case's requests over all replicas; prefix-affinity routing hashes the
prefix to a preferred replica and spills to the least-loaded one when the
preferred replica's queue is too deep. Cache sizes, prefix lengths and arrival
patterns are hypothetical. GKE Inference Gateway implements its own
prefix-cache-aware scheduling; this toy only illustrates why such routing helps
and where it stops helping (hot-spotting).
"""
from __future__ import annotations

from collections import OrderedDict

import numpy as np


class Replica:
    def __init__(self, cache_tokens: int):
        self.cache = OrderedDict()
        self.cap = cache_tokens
        self.used = 0
        self.queue = 0

    def lookup(self, key: str, tokens: int) -> bool:
        if key in self.cache:
            self.cache.move_to_end(key)
            return True
        self.cache[key] = tokens
        self.used += tokens
        while self.used > self.cap and self.cache:
            _, t = self.cache.popitem(last=False)
            self.used -= t
        return False


def simulate(policy: str, n_replicas: int = 4, n_cases: int = 120, requests: int = 3000,
             prefix_tokens: int = 6000, cache_tokens: int = 120_000, zipf_a: float = 1.3,
             spill_queue: int = 12, service_share: float = 1.15, seed: int = 21):
    rng = np.random.default_rng(seed)
    cases = rng.zipf(zipf_a, requests) % n_cases
    reps = [Replica(cache_tokens) for _ in range(n_replicas)]
    hits = 0
    loads = np.zeros(n_replicas, dtype=int)
    for i, c in enumerate(cases):
        # crude drain: per arrival, each replica finishes one queued request with
        # probability service_share / n_replicas, so the fleet runs near 1/service_share load
        done = rng.random(n_replicas) < service_share / n_replicas
        for r, d in zip(reps, done):
            if d:
                r.queue = max(0, r.queue - 1)
        if policy == "round_robin":
            k = i % n_replicas
        elif policy == "prefix_affinity":
            k = (int(c) * 2654435761) % 2**32 % n_replicas  # deterministic hash
            if reps[k].queue > spill_queue:
                k = int(np.argmin([r.queue for r in reps]))
        else:
            raise ValueError(policy)
        hits += reps[k].lookup(f"case-{c}", prefix_tokens)
        reps[k].queue += 1
        loads[k] += 1
    return {
        "policy": policy,
        "prefix_hit_rate": round(hits / requests, 3),
        "prefill_tokens_saved_share": round(hits / requests, 3),
        "load_max_over_mean": round(float(loads.max() / loads.mean()), 3),
        "label": "SIMULATION with hypothetical cache sizes and arrivals",
    }
