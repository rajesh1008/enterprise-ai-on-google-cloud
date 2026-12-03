"""Figures for Chapter 27A, drawn only from runs/ch27a_agentsys_lab.json (synthetic, offline lab).
Every count is produced by the lab's code under stated, seeded fault rates; none is a production measurement."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "figs")
OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((Path(__file__).parents[1] / "runs" / "ch27a_agentsys_lab.json").read_text())
INDIGO, LAV, TEAL, CORAL, GREY, AMBER = "#3949ab", "#d1c4e9", "#00897b", "#ef6c57", "#90a4ae", "#f9a825"
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "svg.hashsalt": "27a"})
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


# 27A.1 the remediation saga: order, pivot and compensations (design)
fig, ax = plt.subplots(figsize=(10.5, 4.6))
ax.set_xlim(0, 10.5); ax.set_ylim(0, 4.6); ax.axis("off")
steps = [("Open plan\n(case store)", LAV), ("Hold\ncollections", LAV), ("Submit CRA\namendment\n(partner, A2A)", LAV),
         ("Approval\n(person,\n5-day timer)", "#fff3e0"), ("Send letter\nPIVOT", CORAL), ("Refund fee\n(retriable)", "#e0f2f1"),
         ("Close case\n(retriable)", "#e0f2f1")]
for i, (s, c) in enumerate(steps):
    x = 0.15 + i * 1.48
    box(ax, x, 2.5, 1.3, 1.25, s, c, ec=INDIGO if i < 4 else (CORAL if i == 4 else TEAL), fs=7.8)
    if i:
        arrow(ax, x - 0.17, 3.12, x - 0.02, 3.12)
comps = ["Cancel plan", "Release hold", "Withdraw\namendment"]
for i, s in enumerate(comps):
    x = 0.15 + i * 1.48
    box(ax, x, 0.75, 1.3, 0.8, s, "#ede7f6", ec=INDIGO, fs=7.6)
    arrow(ax, x + 0.65, 2.45, x + 0.65, 1.6, INDIGO)
ax.annotate("", xy=(0.3, 0.55), xytext=(4.2, 0.55), arrowprops=dict(arrowstyle="->", color=INDIGO, lw=1.2))
ax.text(2.25, 0.3, "compensate in reverse order of completion", ha="center", fontsize=7.8, color=INDIGO)
ax.text(1.95, 4.15, "compensatable", ha="center", fontsize=9, color=INDIGO)
ax.text(7.35, 4.15, "pivot", ha="center", fontsize=9, color=CORAL)
ax.text(9.35, 4.15, "retriable only", ha="center", fontsize=9, color=TEAL)
ax.text(8.3, 1.25, "Every call carries\ncase:step as its\nidempotency key", ha="center", fontsize=8, color="#333")
ax.set_title("Figure 27A.1. The remediation saga: compensatable steps, one pivot, a retriable tail (design)", fontsize=10)
save(fig, "fig_27A_1_saga.png")

# 27A.2 dual write outcomes by design (E1)
e1 = R["E1_dual_write"]
labels = {"D1_write_then_publish": "D1 write,\nthen publish", "D2_publish_then_write": "D2 publish,\nthen write",
          "D3_outbox": "D3 outbox", "D4_outbox_idempotent_consumer": "D4 outbox +\nidempotent consumer"}
cats = [("correct", TEAL), ("lost", AMBER), ("phantom", CORAL), ("duplicate", INDIGO)]
fig, ax = plt.subplots(figsize=(9, 4.4))
xs = list(range(len(labels)))
bottom = [0] * len(xs)
for cat, col in cats:
    vals = [e1["designs"][d][cat] for d in labels]
    ax.bar(xs, vals, bottom=bottom, color=col, label=cat)
    for x, v, b in zip(xs, vals, bottom):
        if v and cat != "correct":
            ax.text(x, b + v / 2, str(v), ha="center", va="center", fontsize=8, color="white")
    bottom = [b + v for b, v in zip(bottom, vals)]
ax.set_xticks(xs, list(labels.values()), fontsize=8.5)
ax.set_ylim(300, 410)
ax.set_ylabel(f"upheld disputes (of {e1['n']}); axis starts at 300")
ax.legend(fontsize=8, ncol=4, loc="upper center")
ax.set_title("Figure 27A.2. Recording a decision and telling the ledger: outcomes under the same injected crashes", fontsize=9.5)
save(fig, "fig_27A_2_dual_write.png")

# 27A.3 saga outcomes by design (E4)
e4 = R["E4_saga"]["designs"]
names = {"S0_script": "S0 script", "S1_in_memory_saga": "S1 in-memory\nsaga", "S2_durable_saga": "S2 durable\nsaga",
         "S3_durable_saga_pivot_last": "S3 durable,\npivot last"}
fig, ax = plt.subplots(figsize=(9, 4.4))
xs = list(range(len(names)))
for i, d in enumerate(names):
    o = e4[d]["outcomes"]
    vals = [o.get("completed", 0), o.get("compensated_cleanly", 0), o.get("inconsistent", 0)]
    b = 0
    for v, col, lab in zip(vals, [TEAL, GREY, CORAL], ["completed", "compensated cleanly", "inconsistent"]):
        ax.bar(i, v, bottom=b, color=col, label=lab if i == 0 else None)
        if v:
            ax.text(i, b + v / 2, str(v), ha="center", va="center", fontsize=8, color="white")
        b += v
ax.set_xticks(xs, list(names.values()), fontsize=8.5)
ax.set_ylabel(f"remediations (of {R['E4_saga']['n']})")
ax.legend(fontsize=8, loc="lower right")
ax.set_title("Figure 27A.3. Ordering, compensation and durability: the same faults, four designs", fontsize=10)
save(fig, "fig_27A_3_saga_outcomes.png")

# 27A.4 contract layers (E6) heatmap
e6 = R["E6_contracts"]
defects = list(e6["defect_layer"].keys())
vals = ["V1_schema", "V2_schema_semantics", "V3_all_four"]
fig, ax = plt.subplots(figsize=(9.5, 4.8))
grid = [[e6["validators"][v]["caught"][d] / max(1, e6["validators"][v]["injected"][d]) for v in vals] for d in defects]
im = ax.imshow(grid, cmap="Purples", vmin=0, vmax=1, aspect="auto")
for i, d in enumerate(defects):
    for j, v in enumerate(vals):
        c = e6["validators"][v]["caught"][d]; n = e6["validators"][v]["injected"][d]
        ax.text(j, i, f"{c}/{n}", ha="center", va="center", fontsize=7.6, color="white" if grid[i][j] > 0.5 else "black")
ax.set_yticks(range(len(defects)), [f"{d.replace('_', ' ')} ({e6['defect_layer'][d]})" for d in defects], fontsize=7.8)
ax.set_xticks(range(len(vals)), ["schema only", "+ semantics", "+ authority\n+ action history"], fontsize=8.5)
ax.set_title("Figure 27A.4. Which layer of a tool contract catches which defect (1,200 proposed calls)", fontsize=10)
save(fig, "fig_27A_4_contract_layers.png")
print("figures written to", OUT)
