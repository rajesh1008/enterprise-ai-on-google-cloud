"""Figures for Chapters 5A and 5B, drawn only from the run records in runs/."""
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "figs")
OUT.mkdir(parents=True, exist_ok=True)
R = Path(__file__).parents[1] / "runs"
credit = json.loads((R / "ch05a_credit_lab.json").read_text())
adapt = json.loads((R / "ch05b_adapt_compare.json").read_text())
INDIGO, LAV, TEAL, CORAL, GREY = "#3949ab", "#d1c4e9", "#00897b", "#ef6c57", "#90a4ae"
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans"})


def box(ax, x, y, w, h, text, fc, ec="none", tc="black", lw=1.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8.5, color=tc, wrap=True)


def arrow(ax, x1, y1, x2, y2, c="#444"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color=c, lw=1.3))


# Figure 5A.2 architecture
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.1, 0.1), 9.8, 5.8, boxstyle="round,pad=0.02", fc="#e0f2f1", ec=TEAL, lw=1.5))
ax.text(0.3, 5.65, "europe-west2 service perimeter", color=TEAL, fontsize=9)
box(ax, 0.4, 4.2, 1.9, 0.9, "Bureau + application\ndata (BigQuery)", "white", TEAL)
box(ax, 2.7, 4.2, 1.9, 0.9, "Point-in-time\nfeature view\n(one transform)", "white", INDIGO)
box(ax, 5.0, 4.2, 2.1, 0.9, "Training pipeline\ntrain > evaluate > gate", "white", INDIGO)
box(ax, 7.5, 4.2, 2.1, 0.9, "Model Registry\ncandidate > champion", "white", INDIGO)
box(ax, 7.5, 2.6, 2.1, 1.0, "Scoring service\ntyped input, pinned\nversion, reason codes", INDIGO, tc="white")
box(ax, 4.6, 2.6, 2.4, 1.0, "Deterministic\nrouting policy\n(notice type dominates)", INDIGO, tc="white")
box(ax, 1.6, 2.6, 2.4, 1.0, "Notice-review agent\nclassifies text,\ndrafts reviewer note", LAV, INDIGO)
box(ax, 4.6, 0.6, 2.4, 1.0, "Named credit reviewer\n(decides)", CORAL, tc="white")
box(ax, 7.5, 0.6, 2.1, 1.0, "Model Risk sign-off\n+ monitoring (PSI,\ncalibration, AIR)", CORAL, tc="white")
box(ax, 0.4, 0.6, 2.6, 1.0, "Notice text\n(never reaches the model)", "white", GREY)
arrow(ax, 2.3, 4.65, 2.7, 4.65); arrow(ax, 4.6, 4.65, 5.0, 4.65); arrow(ax, 7.1, 4.65, 7.5, 4.65)
arrow(ax, 8.55, 4.2, 8.55, 3.6); arrow(ax, 7.5, 3.1, 7.0, 3.1); arrow(ax, 4.0, 3.1, 4.6, 3.1)
arrow(ax, 5.8, 2.6, 5.8, 1.6); arrow(ax, 1.7, 1.6, 2.4, 2.6); arrow(ax, 8.55, 1.6, 8.55, 2.6)
arrow(ax, 3.65, 4.2, 7.6, 3.6, c=GREY)
ax.text(4.2, 3.64, "same transform online (spec hash checked)", fontsize=7.5, color="#555")
fig.tight_layout(); fig.savefig(OUT / "fig_5A_2_architecture.png", dpi=150); plt.close(fig)

# Figure 5A.1 reliability diagram
t = credit["calibration_table_oot"]
fig, ax = plt.subplots(figsize=(6, 4.6))
x = [r["mean_pd"] for r in t]; y = [r["observed_rate"] for r in t]
ax.plot([0, 0.26], [0, 0.26], ls="--", color=GREY, label="perfect calibration")
ax.plot(x, y, marker="o", color=INDIGO, label="champion (out-of-time, deciles)")
ax.set_xlabel("Mean predicted 12-month PD"); ax.set_ylabel("Observed default rate")
fam = credit["champion_family"]; m = credit["models"][fam]["oot_calibrated"]
ax.set_title(f"Reliability, out-of-time 2025-H1 (synthetic)\nAUC {m['auc']}  Brier {m['brier']}  ECE {m['ece']}", fontsize=9.5)
ax.legend(fontsize=8); ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig(OUT / "fig_5A_1_reliability.png", dpi=150); plt.close(fig)

# Figure 5A.3 monitoring under drift
mon = credit["monitoring"]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
fp = mon["feature_psi"]
names = ["raw bureau_score"] + list(fp)
vals = [mon["raw_bureau_score_psi"]] + [fp[k] for k in fp]
a1.barh(names[::-1], vals[::-1], color=[CORAL if v > 0.1 else (INDIGO if v > 0.01 else GREY) for v in vals[::-1]])
a1.set_xscale("log"); a1.axvline(0.1, color=CORAL, ls="--", lw=1); a1.axvline(0.25, color=CORAL, ls=":", lw=1)
a1.set_xlabel("PSI vs development baseline (log scale)"); a1.set_title("Feature stability, 2026-H1 cohort", fontsize=9.5)
labels = ["no drift", "income inflation\n+ bureau rescale", "oracle true PD\n(unavailable)"]
vv = [mon["mean_pd_no_drift"], mon["mean_pd_with_drift"], mon["oracle_true_mean_pd"]]
a2.bar(labels, vv, color=[GREY, INDIGO, TEAL]); a2.set_ylim(0, 0.08)
for i, v in enumerate(vv):
    a2.text(i, v + 0.002, f"{v:.4f}", ha="center", fontsize=9)
a2.set_ylabel("Mean predicted PD, 2026-H1"); a2.set_title(f"Score PSI with drift = {mon['score_psi_with_drift']} (below 0.10),\nyet the portfolio PD is understated", fontsize=9.5)
fig.tight_layout(); fig.savefig(OUT / "fig_5A_3_monitoring.png", dpi=150); plt.close(fig)

# Figure 5B.1 adaptation comparison
fig, ax = plt.subplots(figsize=(9, 4.4))
systems = ["R_rules", "S_specialised", "K_retrieval_knn", "S_star_contaminated"]
lab = ["Rules", "Small n-gram\nclassifier", "Retrieval\nk-NN", "Classifier with\nleaked eval set"]
for k, (sname, col, off) in enumerate([("fixture_52", GREY, -0.18), ("fresh_40", INDIGO, 0.18)]):
    acc = [adapt["results"][sname][s]["accuracy"] for s in systems]
    lo = [a - adapt["results"][sname][s]["accuracy_ci95"][0] for a, s in zip(acc, systems)]
    hi = [adapt["results"][sname][s]["accuracy_ci95"][1] - a for a, s in zip(acc, systems)]
    ax.bar([i + off for i in range(4)], acc, width=0.34, color=col, yerr=[lo, hi], capsize=3,
           label={"fixture_52": "Chapter 1 fixture (52 cases, 31 unique)", "fresh_40": "Fresh paraphrase set (40)"}[sname])
ax.set_xticks(range(4)); ax.set_xticklabels(lab); ax.set_ylim(0, 1.1); ax.set_ylabel("Accuracy (95% Wilson interval)")
ax.set_title("Same systems, two evaluation sets (synthetic notices)", fontsize=9.5); ax.legend(fontsize=8, loc="lower right")
fig.tight_layout(); fig.savefig(OUT / "fig_5B_1_adaptation.png", dpi=150); plt.close(fig)
print(sorted(p.name for p in OUT.glob("*.png")))
