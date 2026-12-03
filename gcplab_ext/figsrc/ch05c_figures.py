"""Figures for Chapter 5C, drawn only from runs/ch05c_serving_lab.json and the
closed-form functions in gcplab_ext.serving. No figure shows a measurement."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

sys.path.insert(0, str(Path(__file__).parents[1]))
from gcplab_ext.serving import specdec  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "figs")
OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((Path(__file__).parents[1] / "runs" / "ch05c_serving_lab.json").read_text())
INDIGO, LAV, TEAL, CORAL, GREY = "#3949ab", "#d1c4e9", "#00897b", "#ef6c57", "#90a4ae"
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "svg.hashsalt": "5c"})
META = {"Software": None}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150, metadata=META)
    plt.close(fig)


def box(ax, x, y, w, h, text, fc, ec="none", tc="black", lw=1.5, fs=8.3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc)


def arrow(ax, x1, y1, x2, y2, c="#444"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color=c, lw=1.3))


# 5C.1 architecture
fig, ax = plt.subplots(figsize=(10, 5.8))
ax.set_xlim(0, 10); ax.set_ylim(0, 6.2); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.1, 0.1), 9.8, 4.6, boxstyle="round,pad=0.02", fc="#e0f2f1", ec=TEAL, lw=1.5))
ax.text(0.3, 4.45, "europe-west2 (London): VPC Service Controls perimeter", color=TEAL, fontsize=9)
box(ax, 0.4, 5.15, 2.4, 0.8, "KYC and notice agents\n(Chapters 12-16)", "white", INDIGO)
box(ax, 3.6, 5.15, 2.8, 0.8, "Halcyon AI gateway (Chapter 26)\nidentity, budget, policy, ledger", INDIGO, tc="white")
box(ax, 7.2, 5.15, 2.4, 0.8, "Managed Gemini endpoint\n(primary path)", LAV, INDIGO)
box(ax, 3.6, 3.3, 2.8, 0.9, "GKE Inference Gateway (GA)\ninternal L7 (gke-l7-rilb)\nprefix-aware endpoint picker", "white", INDIGO)
box(ax, 0.4, 1.5, 2.6, 1.2, "InferencePool\nvLLM pods, Gemma 4 31B\n1 x RTX PRO 6000 each\n(G4, europe-west2-b/c)", INDIGO, tc="white")
box(ax, 3.6, 1.5, 2.8, 1.2, "ComputeClass\non-demand G4 first,\nflex-start (Preview) second\nHPA on queue depth", "white", GREY)
box(ax, 7.0, 1.5, 2.6, 1.2, "Managed Prometheus\nvLLM metrics: waiting,\nKV-cache usage, TTFT", "white", GREY)
box(ax, 0.4, 0.3, 9.2, 0.8, "Weights in Cloud Storage (europe-west2); image pinned by digest; Apache 2.0 licence recorded.\nNo TPU is listed in London, so a TPU path needs a residency decision (Chapter 8).", "white", CORAL, fs=8)
arrow(ax, 2.8, 5.55, 3.6, 5.55); arrow(ax, 6.4, 5.55, 7.2, 5.55)
arrow(ax, 5.0, 5.15, 5.0, 4.2); arrow(ax, 4.2, 3.3, 2.0, 2.7)
arrow(ax, 7.0, 2.1, 6.4, 2.1, c=GREY); arrow(ax, 3.6, 2.1, 3.0, 2.1, c=GREY)
ax.text(6.45, 2.25, "metrics", fontsize=7, color="#555"); ax.text(3.05, 2.25, "scale", fontsize=7, color="#555")
ax.text(5.1, 4.85, "exit route / batch", fontsize=7.5, color="#555")
save(fig, "fig_5C_4_architecture.png")

# 5C.2 KV cache per sequence
rows = R["memory"]["kv_table"]
fig, ax = plt.subplots(figsize=(8.5, 4.4))
for model, col in (("gemma-4-31B-it", INDIGO), ("gemma-4-26B-A4B-it", TEAL)):
    rr = [r for r in rows if r["model"] == model]
    x = [r["context"] / 1024 for r in rr]
    ax.plot(x, [r["kv_per_seq_GB"] for r in rr], marker="o", color=col, label=f"{model}: windowed (as configured)")
    ax.plot(x, [r["kv_per_seq_GB_naive_all_full_layers"] for r in rr], ls="--", marker="x", color=col,
            label=f"{model}: if every layer were full attention")
ax.set_xscale("log", base=2); ax.set_yscale("log")
ax.set_xticks([8, 32, 128]); ax.set_xticklabels(["8K", "32K", "128K"])
ax.set_xlabel("Context length per sequence (tokens)"); ax.set_ylabel("KV cache per sequence, GB (bf16)")
ax.set_title("KV-cache arithmetic from the published Gemma 4 configurations (not measured)", fontsize=9.5)
ax.legend(fontsize=7.5); ax.grid(alpha=0.3, which="both")
save(fig, "fig_5C_1_kvcache.png")

# 5C.3 batching sweep
b = R["batching"]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.0))
for pol, col in (("static", CORAL), ("continuous", INDIGO)):
    rr = [r for r in b if r["policy"] == pol]
    lam = [r["assumptions"]["workload"]["arrival_rate_per_s"] for r in rr]
    a1.plot(lam, [r["throughput_tokens_per_s"] for r in rr], marker="o", color=col, label=pol)
    a2.plot(lam, [r["ttft_p95_s"] for r in rr], marker="o", color=col, label=pol)
a1.set_xlabel("Arrival rate (requests/s)"); a1.set_ylabel("Output tokens/s"); a1.set_title("Throughput", fontsize=9.5)
a2.set_xlabel("Arrival rate (requests/s)"); a2.set_ylabel("Time to first token, p95 (s)"); a2.set_yscale("log")
a2.set_title("Waiting before the first token", fontsize=9.5)
for a in (a1, a2):
    a.grid(alpha=0.3); a.legend(fontsize=8)
fig.suptitle("Simulation with hypothetical step costs, batch limit 16 (not a benchmark)", fontsize=9.5)
save(fig, "fig_5C_2_batching.png")

# 5C.4 speculative decoding
fig, ax = plt.subplots(figsize=(8, 4.2))
g = list(range(1, 11))
for a, col in ((0.6, GREY), (0.7, TEAL), (0.8, INDIGO), (0.9, CORAL)):
    ax.plot(g, [specdec.speedup(a, k, 0.05) for k in g], marker="o", color=col, label=f"acceptance {a}, draft cost 0.05")
    ax.plot(g, [specdec.speedup(a, k, 0.2) for k in g], ls="--", color=col, label=f"acceptance {a}, draft cost 0.2")
ax.axhline(1, color="black", lw=0.8)
ax.set_xlabel("Draft tokens proposed per step (gamma)"); ax.set_ylabel("Expected speed-up (closed form)")
ax.set_title("Speculative decoding: the gain depends on acceptance and draft cost (arithmetic)", fontsize=9.5)
ax.legend(fontsize=7, ncol=2); ax.grid(alpha=0.3)
save(fig, "fig_5C_3_specdec.png")

# 5C.5 capacity
c = R["capacity"]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.0))
a1.step(range(24), c["hourly_curve"], where="mid", color=INDIGO)
cap = c["prices"]["reserved_unit_tokens_per_s"]
for u in (1, 3, 6):
    a1.axhline(u * cap, ls="--", color=GREY); a1.text(0.2, u * cap + 5, f"{u} reserved unit(s)", fontsize=7.5)
a1.set_xlabel("Hour of day"); a1.set_ylabel("Demand (tokens/s)"); a1.set_title("Hypothetical weekday demand", fontsize=9.5)
u = [r["units"] for r in c["by_units"]]
a2.bar(u, [r["reserved"] for r in c["by_units"]], color=INDIGO, label="reserved")
a2.bar(u, [r["spill_on_demand"] for r in c["by_units"]], bottom=[r["reserved"] for r in c["by_units"]], color=CORAL, label="on-demand spill")
a2.set_xlabel("Reserved units"); a2.set_ylabel("Monthly cost (hypothetical units)")
a2.set_title(f"Break-even utilisation {c['break_even_utilisation']:.0%}: cheapest at {c['cheapest_units']} unit(s)", fontsize=9.5)
a2.legend(fontsize=8)
for a in (a1, a2):
    a.grid(alpha=0.3)
save(fig, "fig_5C_5_capacity.png")
print("ok")
