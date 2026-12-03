"""Capacity planning and the provisioned-versus-on-demand break-even.

Every price in this module is a PLACEHOLDER parameter. Real prices vary by model,
region, term and date and must be read from the provider's pricing page on the
day of the decision. The functions take prices as arguments so that nobody can
mistake the defaults for quotations.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


def replicas_needed(peak_rps: float, tokens_out_per_req: float, tokens_per_s_per_replica: float,
                    target_utilisation: float = 0.6, n_plus: int = 1) -> int:
    """Replicas to carry the peak at a target utilisation, plus N spare for failure or rollout.

    ``tokens_per_s_per_replica`` must come from your own load test of the chosen
    engine, model, accelerator and prompt mix; it is the one input arithmetic cannot supply.
    """
    demand = peak_rps * tokens_out_per_req
    return math.ceil(demand / (tokens_per_s_per_replica * target_utilisation)) + n_plus


def littles_law_concurrency(rps: float, mean_latency_s: float) -> float:
    return rps * mean_latency_s


@dataclass(frozen=True)
class Prices:
    """Hypothetical unit prices. Units are 'currency units', deliberately unnamed."""
    on_demand_per_1k_tokens: float = 0.01
    reserved_unit_per_month: float = 700.0
    reserved_unit_tokens_per_s: float = 50.0  # throughput one reserved unit sustains


def monthly_cost(tokens_per_month: float, peak_tokens_per_s: float, units: int, p: Prices) -> dict:
    """Reserve ``units``; traffic above their capacity spills to on-demand.

    Assumes the peak lasts ``peak_fraction`` of the month implicitly via the
    tokens figure: the spill is the share of monthly tokens above reserved
    capacity, approximated by the share of peak above capacity. Crude by design;
    replace with an hourly demand curve when you have one.
    """
    cap = units * p.reserved_unit_tokens_per_s
    spill_share = max(0.0, (peak_tokens_per_s - cap) / peak_tokens_per_s) if peak_tokens_per_s else 0.0
    reserved = units * p.reserved_unit_per_month
    on_demand = tokens_per_month * spill_share / 1000 * p.on_demand_per_1k_tokens
    return {"units": units, "reserved": reserved, "spill_on_demand": round(on_demand, 2),
            "total": round(reserved + on_demand, 2), "spill_share": round(spill_share, 3)}


def break_even_utilisation(p: Prices, seconds_per_month: float = 30 * 86400) -> float:
    """Utilisation of a reserved unit above which reserving is cheaper than on-demand."""
    full = p.reserved_unit_tokens_per_s * seconds_per_month / 1000 * p.on_demand_per_1k_tokens
    return p.reserved_unit_per_month / full


def hourly_curve_cost(hourly_tokens_per_s: list[float], units: int, p: Prices) -> dict:
    """Cost against an hourly demand curve (one value per hour of a 30-day month or a repeating day)."""
    cap = units * p.reserved_unit_tokens_per_s
    hours = len(hourly_tokens_per_s)
    scale = (30 * 24) / hours
    spill_tokens = sum(max(0.0, d - cap) * 3600 for d in hourly_tokens_per_s) * scale
    used = sum(min(d, cap) for d in hourly_tokens_per_s) / (cap * hours) if cap else 0.0
    reserved = units * p.reserved_unit_per_month
    od = spill_tokens / 1000 * p.on_demand_per_1k_tokens
    return {"units": units, "reserved": reserved, "spill_on_demand": round(od, 2), "total": round(reserved + od, 2),
            "reserved_utilisation": round(used, 3)}
