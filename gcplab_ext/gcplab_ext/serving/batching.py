"""Static versus continuous batching: a discrete-time SIMULATION.

This is not a benchmark. The step-time model is a stated assumption:
    step_seconds = base_s + per_seq_s * active_sequences
which captures the one property that matters for the comparison: a decode step
costs roughly the same whether a slot is busy or idle, so idle slots are waste.
Prefill is modelled as ``prefill_steps`` extra steps for an arriving request.
The parameters are hypothetical and are reported with every result.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Workload:
    n_requests: int = 400
    arrival_rate_per_s: float = 4.0
    out_tokens_median: int = 180
    out_tokens_sigma: float = 0.8  # lognormal shape: long tail like real generation lengths
    seed: int = 7


@dataclass(frozen=True)
class StepModel:
    base_s: float = 0.020
    per_seq_s: float = 0.0008
    prefill_steps: int = 2


def make_requests(w: Workload):
    rng = np.random.default_rng(w.seed)
    gaps = rng.exponential(1 / w.arrival_rate_per_s, w.n_requests)
    arrivals = np.cumsum(gaps)
    lengths = np.maximum(8, rng.lognormal(np.log(w.out_tokens_median), w.out_tokens_sigma, w.n_requests)).astype(int)
    return arrivals, lengths


def simulate(policy: str, w: Workload = Workload(), m: StepModel = StepModel(), max_batch: int = 16):
    """policy: 'static' (wait for a batch, run until the longest finishes) or 'continuous'."""
    arrivals, lengths = make_requests(w)
    n = len(arrivals)
    t = 0.0
    nxt = 0
    queue: list[int] = []
    active: dict[int, int] = {}  # request -> tokens remaining (prefill counted as tokens)
    first_token: dict[int, float] = {}
    done: dict[int, float] = {}
    busy_slot_steps = 0
    total_slot_steps = 0
    while len(done) < n:
        while nxt < n and arrivals[nxt] <= t:
            queue.append(nxt)
            nxt += 1
        if policy == "continuous":
            while queue and len(active) < max_batch:
                r = queue.pop(0)
                active[r] = int(lengths[r]) + m.prefill_steps
        elif policy == "static":
            if not active and queue:
                take = queue[:max_batch]
                del queue[:max_batch]
                for r in take:
                    active[r] = int(lengths[r]) + m.prefill_steps
        else:
            raise ValueError(policy)
        if not active:
            t = float(arrivals[nxt]) if nxt < n else t
            continue
        step = m.base_s + m.per_seq_s * (len(active) if policy == "continuous" else max_batch)
        t += step
        total_slot_steps += max_batch
        busy_slot_steps += len(active)
        for r in list(active):
            active[r] -= 1
            if active[r] == int(lengths[r]) and r not in first_token:
                first_token[r] = t
            if active[r] <= 0:
                done[r] = t
                del active[r]
        if policy == "static" and active and all(v <= 0 for v in active.values()):
            active.clear()
    ttft = np.array([first_token[r] - arrivals[r] for r in range(n)])
    e2e = np.array([done[r] - arrivals[r] for r in range(n)])
    makespan = max(done.values()) - float(arrivals[0])
    return {
        "policy": policy,
        "max_batch": max_batch,
        "requests": n,
        "output_tokens": int(lengths.sum()),
        "throughput_tokens_per_s": round(float(lengths.sum()) / makespan, 1),
        "ttft_p50_s": round(float(np.percentile(ttft, 50)), 3),
        "ttft_p95_s": round(float(np.percentile(ttft, 95)), 3),
        "e2e_p95_s": round(float(np.percentile(e2e, 95)), 2),
        "slot_occupancy": round(busy_slot_steps / total_slot_steps, 3),
        "assumptions": {"step_model": m.__dict__, "workload": w.__dict__},
        "label": "SIMULATION with hypothetical step costs; not a measurement",
    }
