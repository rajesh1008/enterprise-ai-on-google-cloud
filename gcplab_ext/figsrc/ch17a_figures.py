"""Figures for Chapter 17A, drawn only from runs/ch17a_context_lab.json. Reader outcomes are simulation results from
deterministic stand-in readers; no figure shows a Gemini measurement."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "figs")
OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((Path(__file__).parents[1] / "runs" / "ch17a_context_lab.json").read_text())
INDIGO, LAV, TEAL, CORAL, GREY, AMBER = "#3949ab", "#d1c4e9", "#00897b", "#ef6c57", "#90a4ae", "#f9a825"
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "svg.hashsalt": "17a"})
META = {"Software": None}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150, metadata=META)
    plt.close(fig)


def box(ax, x, y, w, h, text, fc, ec="none", tc="black", fs=8.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.4))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc)


def arrow(ax, x1, y1, x2, y2, c="#444"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color=c, lw=1.3))


# 17A.1 the governed assembly pipeline
fig, ax = plt.subplots(figsize=(10, 5.2))
ax.set_xlim(0, 10); ax.set_ylim(0, 5.6); ax.axis("off")
srcs = ["Platform instruction\n(authority 1)", "Bank policy\n(authority 2)", "Case record and history\n(authority 3)",
        "Tool results\n(authority 4)", "Agent memory\n(authority 5)", "Conversation\n(authority 6)", "External content\n(authority 7)"]
for i, s in enumerate(srcs):
    box(ax, 0.1, 5.0 - i * 0.72, 2.1, 0.58, s, LAV, fs=7.6)
    arrow(ax, 2.25, 5.29 - i * 0.72, 2.75, 2.9)
box(ax, 2.8, 2.1, 1.6, 1.6, "Filter\ntenant\nvalidity\nscope\nscreen", "#e8eaf6", INDIGO, fs=8)
arrow(ax, 4.45, 2.9, 4.85, 2.9)
box(ax, 4.9, 2.1, 1.5, 1.6, "Budget\nreserved\nsections\nand caps", "#e8eaf6", INDIGO, fs=8)
arrow(ax, 6.45, 2.9, 6.85, 2.9)
box(ax, 6.9, 2.1, 1.5, 1.6, "Order, label\nand fence\nquestion first\nand last", "#e8eaf6", INDIGO, fs=8)
arrow(ax, 8.45, 2.9, 8.75, 2.9)
box(ax, 8.8, 2.3, 1.1, 1.2, "Packet", INDIGO, tc="white", fs=9)
box(ax, 4.9, 0.35, 5.0, 0.95, "Context manifest: every span included or dropped, with reason,\nsource, span SHA-256 and packet SHA-256 "
    f"(example: {R['manifest_example']['included']} included, rebuild identical)", "#e0f2f1", TEAL, fs=7.8)
arrow(ax, 7.6, 2.05, 7.6, 1.35, TEAL)
ax.set_title("Figure 17A.1. Halcyon's governed context assembly (design; synthetic lab)", fontsize=10)
save(fig, "fig_17A_1_assembly.png")

# 17A.2 length and position, stand-in R1
fig, ax = plt.subplots(figsize=(9, 4.6))
Ls = [1000, 2000, 4000, 8000, 16000, 32000, 64000, 128000]
for pos, c in (("start", INDIGO), ("middle", CORAL), ("end", TEAL)):
    ys = [R["length"]["gold only"][f"{L} | {pos}"]["correct"]["rate"] for L in Ls]
    ax.plot(Ls, ys, marker="o", color=c, label=f"evidence at {pos}")
ys = [R["length"]["gold + three distractors, labelled"][f"{L} | middle"]["correct"]["rate"] for L in Ls]
ax.plot(Ls, ys, marker="s", ls="--", color=GREY, label="middle, with three labelled distractors")
ax.axvline(6000, color=AMBER, ls=":"); ax.text(6300, 0.08, "R1 knee (assumed)\n6,000 tokens", fontsize=8, color="#8d6e00")
ax.set_xscale("log"); ax.set_ylim(0, 1.05); ax.set_xlabel("packet length, tokens (regex approximation)")
ax.set_ylabel("share answered correctly"); ax.legend(fontsize=8, loc="lower left")
ax.set_title("Figure 17A.2. Simulation: stand-in reader R1, one governing passage padded with irrelevant manual text", fontsize=9.5)
save(fig, "fig_17A_2_length_position.png")

# 17A.3 what survives compression and long horizons
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.4))
names = [("none | keep 1.0", "none"), ("salience | keep 0.5", "salience 50%"), ("summary_plus_recent_5 | keep 0.5", "summary + last 5"),
         ("window | keep 0.5", "window 50%"), ("protected | keep 0.25", "protected 25%")]
C = R["compression"]
xs = range(len(names))
a1.bar(xs, [C[k]["correct"]["rate"] for k, _ in names], color=TEAL, label="correct")
a1.bar(xs, [C[k]["wrong"]["rate"] for k, _ in names], bottom=[C[k]["correct"]["rate"] for k, _ in names], color=CORAL, label="wrong")
a1.bar(xs, [C[k]["abstain"]["rate"] for k, _ in names], bottom=[C[k]["correct"]["rate"] + C[k]["wrong"]["rate"] for k, _ in names], color=GREY, label="no answer")
for i, (k, _) in enumerate(names):
    a1.text(i, 1.02, f"{C[k]['mean_tokens']:,}", ha="center", fontsize=7.5)
a1.set_xticks(list(xs)); a1.set_xticklabels([n for _, n in names], rotation=25, ha="right", fontsize=8)
a1.set_ylim(0, 1.12); a1.set_title("Hold status after compressing 60 case histories\n(ideal reader R0; mean tokens above bars)", fontsize=9)
a1.legend(fontsize=7.5, loc="lower left")
H = R["horizon"]; steps = [12, 20, 30, 45, 60, 120]
for strat, c in (("full history", GREY), ("sliding window, last 8 steps", CORAL),
                 ("compaction: summary + last 5 events", AMBER), ("pinned constraint in session state + compaction", TEAL)):
    a2.plot(steps, [H[f"{strat} | step {s}"]["correct"]["rate"] for s in steps], marker="o", color=c, label=strat)
a2.set_ylim(0, 1.05); a2.set_xlabel("agent step at which the constraint is tested"); a2.set_ylabel("constraint honoured (R1)")
a2.set_title("A bereavement hold stated once, 40 episodes", fontsize=9); a2.legend(fontsize=7, loc="lower left")
fig.suptitle("Figure 17A.3. What survives compression and long horizons (synthetic; stand-in readers)", fontsize=10)
save(fig, "fig_17A_3_compression_horizon.png")

# 17A.4 integrated S12 packet
fig, ax = plt.subplots(figsize=(10, 4.4))
arms = ["long context: everything, unlabelled", "naive RAG, budget 1,000 tokens", "naive RAG, budget 4,000 tokens",
        "governed assembly, budget 1,500 tokens"]
labels = ["Long context,\neverything", "Naive RAG,\n1,000-token budget", "Naive RAG,\n4,000 (did not bind)", "Governed,\n1,500-token budget"]
S = R["s12"]
for j, (rn, c) in enumerate((("R0", INDIGO), ("R1", LAV))):
    vals = [S[f"{a} | {rn}"]["all_three_correct"]["rate"] for a in arms]
    xs = [i + (j - 0.5) * 0.38 for i in range(4)]
    ax.bar(xs, vals, 0.36, color=c, label=f"{rn} ({'ideal' if rn == 'R0' else 'limited'} stand-in)")
    for x, v in zip(xs, vals):
        ax.text(x, v + 0.015, f"{v:.0%}", ha="center", fontsize=8)
for i, a in enumerate(arms):
    ax.text(i, 0.99, f"{S[a + ' | R0']['mean_tokens']:,} tokens", ha="center", fontsize=8)
ax.set_xticks(range(4)); ax.set_xticklabels(labels, fontsize=8.5); ax.set_ylim(0, 1.05)
ax.set_ylabel("all three facts right"); ax.legend(fontsize=8, loc="center left")
ax.set_title("Figure 17A.4. S12 reply packets for 60 synthetic customers: policy deadline, language and hold status", fontsize=9.5)
save(fig, "fig_17A_4_s12_assembly.png")
