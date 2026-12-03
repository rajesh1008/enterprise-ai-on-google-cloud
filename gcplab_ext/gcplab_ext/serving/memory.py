"""Model-weight and KV-cache memory arithmetic.

The KV-cache formula: for every attention layer that keeps a cache,
    bytes per token = 2 (K and V) x kv_heads x head_dim x bytes_per_element
and a sliding-window layer never holds more than `window` tokens. Layers that
share K and V (``attention_k_eq_v`` in the Gemma 4 configuration) may store one
tensor instead of two; whether a given serving engine exploits that is an
implementation detail, so the calculator reports both bounds.

All results are arithmetic. They are not measurements of any serving engine.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .accelerators import CATALOGUE, Accelerator

DTYPE_BYTES = {"bf16": 2.0, "fp8": 1.0, "int8": 1.0, "int4": 0.5}


@dataclass(frozen=True)
class LayerGroup:
    n_layers: int
    kv_heads: int
    head_dim: int
    window: int | None = None  # None = full attention
    k_eq_v: bool = False


@dataclass(frozen=True)
class ModelSpec:
    name: str
    params: float  # total parameters held in memory
    groups: tuple[LayerGroup, ...]
    max_context: int
    source: str = ""
    shared_kv_layers: int = 0  # layers that reuse another layer's cache (Gemma E-series)
    active_params: float | None = None  # mixture-of-experts: parameters read per token
    notes: list[str] = field(default_factory=list, compare=False, hash=False)


def spec_from_hf_config(path: str | Path, params: float, name: str | None = None,
                        active_params: float | None = None) -> ModelSpec:
    """Build a ModelSpec from a published Hugging Face ``config.json``.

    ``params`` comes from the model card because config files do not state it.
    """
    cfg = json.loads(Path(path).read_text())
    t = cfg.get("text_config", cfg)
    types = t.get("layer_types") or ["full_attention"] * t["num_hidden_layers"]
    shared = int(t.get("num_kv_shared_layers") or 0)
    k_eq_v = bool(t.get("attention_k_eq_v", False))
    n_full = types.count("full_attention")
    n_slide = types.count("sliding_attention")
    # Shared-KV layers (if any) are the last `shared` layers; they hold no cache of their own.
    if shared:
        tail = types[-shared:]
        n_full -= tail.count("full_attention")
        n_slide -= tail.count("sliding_attention")
    g_heads = t.get("num_global_key_value_heads") or t["num_key_value_heads"]
    g_dim = t.get("global_head_dim") or t["head_dim"]
    groups = []
    if n_slide:
        groups.append(LayerGroup(n_slide, t["num_key_value_heads"], t["head_dim"], t.get("sliding_window"), False))
    if n_full:
        groups.append(LayerGroup(n_full, g_heads, g_dim, None, k_eq_v))
    return ModelSpec(name or Path(path).stem, params, tuple(groups), t.get("max_position_embeddings", 0),
                     source=str(Path(path).name), shared_kv_layers=shared,
                     active_params=active_params)


def weight_bytes(spec: ModelSpec, dtype: str = "bf16") -> float:
    return spec.params * DTYPE_BYTES[dtype]


def kv_bytes_per_sequence(spec: ModelSpec, context: int, kv_dtype: str = "bf16", share_k_v: bool = False) -> float:
    b = DTYPE_BYTES[kv_dtype]
    total = 0.0
    for g in spec.groups:
        tokens = min(context, g.window) if g.window else context
        tensors = 1 if (share_k_v and g.k_eq_v) else 2
        total += g.n_layers * tensors * g.kv_heads * g.head_dim * b * tokens
    return total


def naive_kv_bytes_per_sequence(spec: ModelSpec, context: int, kv_dtype: str = "bf16") -> float:
    """What you would get by ignoring windows and K=V sharing: every layer, full context."""
    b = DTYPE_BYTES[kv_dtype]
    return sum(g.n_layers * 2 * g.kv_heads * g.head_dim * b * context for g in spec.groups)


@dataclass
class Fit:
    accelerator: str
    n_devices: int
    weight_dtype: str
    kv_dtype: str
    context: int
    usable_bytes: float
    weights_bytes: float
    kv_per_seq_bytes: float
    max_sequences: int
    fits: bool
    decode_bound_tokens_per_s_per_seq: float | None
    note: str


def fit(spec: ModelSpec, acc: Accelerator | str, *, n_devices: int = 1, weight_dtype: str = "bf16",
        kv_dtype: str = "bf16", context: int = 8192, utilisation: float = 0.90,
        activation_reserve_frac: float = 0.05, share_k_v: bool = False) -> Fit:
    """How many sequences of ``context`` tokens fit beside the weights.

    ``utilisation`` stands in for the serving engine's memory-utilisation setting;
    ``activation_reserve_frac`` reserves a slice for activations and buffers. Both
    are assumptions, printed with every result.

    The decode bound is the classic memory-bandwidth roofline for a single
    sequence: each new token must read every weight byte and that sequence's KV
    cache once. It is an upper bound, never a prediction. For a mixture-of-experts
    model only the active parameters are read for one sequence's token, so the
    bound uses ``active_params``; at larger batches more experts are touched and
    the bound falls towards the dense figure. Multi-device figures assume ideal
    tensor parallelism and ignore interconnect cost, which is optimistic on
    PCIe-only machines such as G2 and G4.
    """
    a = CATALOGUE[acc] if isinstance(acc, str) else acc
    usable = a.memory_bytes * n_devices * utilisation * (1 - activation_reserve_frac)
    w = weight_bytes(spec, weight_dtype)
    kv = kv_bytes_per_sequence(spec, context, kv_dtype, share_k_v)
    free = usable - w
    n = int(free // kv) if free > 0 and kv > 0 else 0
    read = (spec.active_params or spec.params) * DTYPE_BYTES[weight_dtype]
    bound = (a.bandwidth_bytes_per_s * n_devices) / (read + kv) if free > 0 else None
    return Fit(a.key, n_devices, weight_dtype, kv_dtype, context, usable, w, kv, n, n >= 1, bound,
               f"utilisation={utilisation}, activation_reserve={activation_reserve_frac}, share_k_v={share_k_v}")


FIXTURES = Path(__file__).parent / "fixtures"

# Parameter counts from the Gemma 4 model card on Hugging Face (read 1 December 2026):
# 31B dense = 30.7B; 26B A4B = 25.2B total (3.8B active); E4B = 8B with embeddings.
GEMMA4 = {
    "gemma-4-31B-it": (30.7e9, None),
    "gemma-4-26B-A4B-it": (25.2e9, 3.8e9),
    "gemma-4-E4B-it": (8.0e9, None),
}

# Google's Gemma 4 overview publishes approximate inference memory (BF16), read
# 1 December 2026 at https://ai.google.dev/gemma/docs/core (Gemma 4 model overview).
# Its caption says the figures are based on parameter count, quantisation level and a 20% overhead;
# it does not state which parameter count. The lab compares them with its own arithmetic.
GOOGLE_PUBLISHED_BF16_GB = {"gemma-4-31B-it": 69.9, "gemma-4-26B-A4B-it": 57.7, "gemma-4-E4B-it": 17.9}


def gemma4_specs() -> dict[str, ModelSpec]:
    return {k: spec_from_hf_config(FIXTURES / f"{k}.config.json", p, k, a) for k, (p, a) in GEMMA4.items()}
