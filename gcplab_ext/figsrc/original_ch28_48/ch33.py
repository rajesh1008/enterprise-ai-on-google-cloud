import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
plt.rcParams["text.parse_math"] = False
D = json.load(open("/workspace/book/lab/gcplab/runs/ch33_cost.json"))
C = D["configs"]; comp = D["baseline_components"]

# Fig 1: what one case calls
fig, ax = canvas(10, 4.2, 10, 5)
steps = [("S02\nclassifier\nFlash-Lite", comp["S02 classifier"], G1), ("S03\nnotes reader\n3.5 Flash", comp["S03 notes reader"], IND),
         ("S06\ndocument reader\n3.5 Flash, per doc", comp["S06 document reader"], CORAL), ("S12\ndrafting\n3.5 Flash", comp["S12 drafting"], LAV),
         ("Supervisor\ncheck\n3.5 Flash", comp["Supervisor"], SKY), ("Platform\nWorkflows, runtime,\nsearch, logs", comp["Platform"], TEAL)]
for i, (t, v, c) in enumerate(steps):
    x = 0.2 + i * 1.65; box(ax, x, 2.2, 1.45, 1.6, t, c, fs=8)
    ax.text(x + 0.72, 1.8, f"${v:.4f}", ha="center", fontsize=9, fontweight="bold", color=CH)
    if i < 5: arrow(ax, x + 1.45, 3.0, x + 1.65, 3.0)
ax.text(0.2, 4.5, f"Baseline KYC refresh case: 7.09 calls on average, mean ${C['baseline']['mean_cost']:.4f} per case (simulated tokens, rate card 2026-11-14.1)", fontsize=9)
ax.text(0.2, 1.0, "Mean cost per case by step, over 600 evaluation cases", fontsize=8.5, color=G1)
save(fig, "ch33-fig01-what-a-case-calls")

# Fig 2: Signature 17, cost per case waterfall with quality
fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4), gridspec_kw={"width_ratios": [2.3, 1]})
b = C["baseline"]["mean_cost"]
l1 = b - C["L1_thinking"]["mean_cost"]; l2 = b - C["L2_cascade"]["mean_cost"]; l3 = b - C["L3_cache"]["mean_cost"]
final = C["all_levers"]["mean_cost"]; inter = (b - final) - (l1 + l2 + l3)
bars = [("Baseline", 0, b, IND), ("L1 thinking\nlow, not drafting", b - l1, l1, CORAL), ("L2 deterministic\nchecks first", b - l1 - l2, l2, CORAL),
        ("L3 cache the\nstanding prefix", b - l1 - l2 - l3, l3, CORAL), ("Overlap\n(levers interact)", final, -inter, G1), ("After", 0, final, TEAL)]
for i, (lab, bot, h, c) in enumerate(bars):
    ax.bar(i, h, bottom=bot, color=c, width=0.6)
    top = bot + h if h > 0 else bot
    ax.text(i, max(bot + h, bot) + 0.002, f"${abs(h):.4f}", ha="center", fontsize=8)
ax.set_xticks(range(len(bars))); ax.set_xticklabels([x[0] for x in bars], fontsize=7.5)
ax.set_ylabel("mean USD per case"); ax.set_ylim(0, 0.115)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
ax.set_title(f"Signature 17. Cost per KYC case: ${b:.4f} to ${final:.4f} ({C['all_levers']['saving_vs_baseline']:.0%} down)", fontsize=9.5, loc="left")
q = [("Baseline", C["baseline"]), ("All levers", C["all_levers"]), ("Injected\ncache", C["injected"])]
for i, (lab, v) in enumerate(q):
    acc = v["correct"] / v["n"]; lo, hi = v["acc_ci"]
    ax2.bar(i, acc * 100, color=[IND, TEAL, CORAL][i], width=0.6)
    ax2.errorbar(i, acc * 100, yerr=[[100 * (acc - lo)], [100 * (hi - acc)]], color=CH, capsize=4)
    ax2.text(i, 101, f"{v['correct']}/600", ha="center", fontsize=8)
ax2.set_ylim(75, 104); ax2.set_xticks(range(3)); ax2.set_xticklabels([x[0] for x in q], fontsize=8)
ax2.set_ylabel("cases correct (%)"); ax2.set_title("Quality, same 600 cases", fontsize=9.5, loc="left")
for sp in ("top", "right"): ax2.spines[sp].set_visible(False)
save(fig, "ch33-fig05-signature-cost-per-case")

# Fig 3: thinking share and per-step decomposition
fig, ax = plt.subplots(figsize=(9, 3.4))
left = 0
for (k, v), c in zip(comp.items(), [G1, IND, CORAL, LAV, SKY, TEAL]):
    ax.barh(0, v, left=left, color=c); ax.text(left + v / 2, 0.42, k.replace(" ", "\n", 1), ha="center", fontsize=7.5)
    left += v
ax.barh(-1, D["baseline_thinking_share_of_model_cost"] * C["baseline"]["model"], color=CORAL, alpha=0.6)
ax.text(0.001, -1.45, f"Reasoning tokens: {D['baseline_thinking_share_of_model_cost']:.0%} of baseline model cost", fontsize=8.5)
ax.set_yticks([]); ax.set_xlabel("USD per case (baseline mean)"); ax.set_ylim(-1.8, 1.1)
for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
save(fig, "ch33-fig02-decomposition")

# Fig 4: cost against quality for each configuration
fig, ax = plt.subplots(figsize=(8.5, 4.4))
lbl = {"baseline": "baseline", "L1_thinking": "L1 low thinking, drafting dynamic", "L1_all_low": "L1 low thinking everywhere",
       "L2_cascade": "L2 deterministic checks first", "L3_cache": "L3 cache standing prefix", "all_levers": "all three levers",
       "injected": "injected: top-8 cache, no retrieval"}
for k, v in C.items():
    ok = v["vs_baseline"] is None or v["vs_baseline"]["noninferior"]
    ax.scatter(v["mean_cost"], 100 * v["correct"] / v["n"], s=60, color=TEAL if ok else CORAL)
    off = {"L3_cache": (0, 10), "baseline": (8, -12), "L1_thinking": (6, -12)}.get(k, (6, -3))
    ax.annotate(lbl[k], (v["mean_cost"], 100 * v["correct"] / v["n"]), xytext=off, textcoords="offset points", fontsize=7.5,
                ha="center" if k == "L3_cache" else "left")
ax.set_xlabel("mean USD per case"); ax.set_ylabel("cases correct (%)"); ax.set_xlim(0.045, 0.125)
ax.set_title("Teal: non-inferior to baseline (paired, 1-point margin). Coral: fails.", fontsize=9, loc="left")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch33-fig03-cost-vs-quality")

# Fig 5: the document cascade
fig, ax = canvas(10, 3.6, 10, 4.2)
box(ax, 0.2, 1.6, 1.9, 1.2, "Document\narrives", G1)
box(ax, 2.6, 1.6, 2.4, 1.2, "Deterministic checks\n(MRZ checksum, dates,\nname match, Ch22)", TEAL)
box(ax, 5.6, 2.6, 2.0, 1.0, "Conclusive:\nno model call", TEAL)
box(ax, 5.6, 0.6, 2.0, 1.0, "Inconclusive:\nmodel reads it", CORAL)
box(ax, 8.1, 1.6, 1.7, 1.2, "Same contract\nto S12", IND)
arrow(ax, 2.1, 2.2, 2.6, 2.2); arrow(ax, 5.0, 2.4, 5.6, 3.1); arrow(ax, 5.0, 2.0, 5.6, 1.1)
arrow(ax, 7.6, 3.1, 8.1, 2.4); arrow(ax, 7.6, 1.1, 8.1, 2.0)
ax.text(0.2, 0.15, f"Model calls per case {C['baseline']['calls']:.2f} to {C['L2_cascade']['calls']:.2f}; cost {C['L2_cascade']['saving_vs_baseline']:.0%} down; quality {C['L2_cascade']['correct']}/600 vs {C['baseline']['correct']}/600", fontsize=8.5)
save(fig, "ch33-fig04-cascade")

# Fig 6: cache composition, right and wrong
fig, axs = plt.subplots(2, 1, figsize=(9.5, 3.6))
for ax, title, parts in [(axs[0], "Right: cache the standing prefix, retrieve per case after it", [(5600, TEAL, "cached prefix 5,600"), (1400, IND, "retrieved 1,400"), (2200, G1, "case context")]),
                         (axs[1], "Injected: cache the eight most-used chunks, switch retrieval off", [(5600, TEAL, "cached prefix"), (2800, CORAL, "top-8 chunks cached (no POL-KYC-14, -18)"), (2200, G1, "case context")])]:
    l = 0
    for w, c, t in parts:
        ax.barh(0, w, left=l, color=c, height=0.6); ax.text(l + w / 2, 0, t, ha="center", va="center", fontsize=7.5, color="white" if c != G1 else CH)
        l += w
    ax.set_xlim(0, 10800); ax.set_yticks([]); ax.set_title(title, fontsize=9, loc="left")
    for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
axs[1].set_xlabel("input tokens to S12 (drafting)")
save(fig, "ch33-fig06-cache-composition")

# Fig 7: injected by stratum
B = D["injected_by_stratum"]
fig, ax = plt.subplots(figsize=(8.5, 3.4))
for i, (s, v) in enumerate(B.items()):
    ax.barh(i, v["correct"], color=TEAL); ax.barh(i, v["n"] - v["correct"], left=v["correct"], color=CORAL)
    ax.text(v["n"] + 4, i, f"{v['correct']}/{v['n']} correct, {v['missing_chunk']} missing the chunk", va="center", fontsize=8)
ax.set_yticks(range(len(B))); ax.set_yticklabels([s.replace("_", " ") for s in B], fontsize=8.5); ax.set_xlim(0, 560)
ax.set_title(f"Injected cache: {1 - C['injected']['mean_cost'] / C['all_levers']['mean_cost']:.1%} cheaper than all levers, {C['injected']['correct']}/600 correct", fontsize=9, loc="left")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch33-fig07-injected-strata")

# Fig 8: fully loaded
F = D["fixed_monthly"]
fig, ax = plt.subplots(figsize=(8.5, 4.0))
for i, k in enumerate(("baseline", "all_levers", "all_levers_batch_eval")):
    var = C[k if k in C else "all_levers"]["mean_cost"] * D["monthly_cases"]; l = 0
    parts = [("production cases", var, IND)] + [(n.replace("_", " "), v, c) for (n, v), c in zip(F[k].items(), [CORAL, LAV, G1, SKY])]
    for n, v, c in parts:
        ax.barh(i, v, left=l, color=c, label=n if i == 0 else None); l += v
    ax.text(l + 5, i, f"${l:,.0f}/month, ${D['fully_loaded_per_case'][k]:.4f} per case", va="center", fontsize=8)
ax.set_yticks([0, 1, 2]); ax.set_yticklabels(["baseline", "all levers", "all levers,\nbatch evaluation"]); ax.set_xlim(0, 720)
ax.set_xlabel("USD per month at 1,725 cases (fixed items illustrative)")
ax.legend(fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.32), frameon=False)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch33-fig08-fully-loaded")

# Fig 9: scoreboard
items = [("CPC-1", "Cost per KYC case known, with distribution", f"${C['all_levers']['mean_cost']:.4f} mean, p90 ${C['all_levers']['p90_cost']:.4f}", "met"),
         ("CPC-2", "Cost down at non-inferior quality", f"{C['all_levers']['saving_vs_baseline']:.0%} variable, {D['fully_loaded_saving']:.0%} loaded", "met"),
         ("CPC-3", "Every lever has a quality test", "4 of 4 tests, 1 lever refused", "met"),
         ("CPC-4", "Cache composition checked per call", "66 missing chunks caught", "met"),
         ("CPC-5", "Cost from live billing export", "not run: no project", "open"),
         ("CPC-6", "Platform unit prices verified", "placeholders marked VERIFY", "open")]
fig, ax = canvas(10, 4.4, 10, 6.6)
for i, (k, d, r, st) in enumerate(items):
    y = 5.9 - i * 1.0
    ax.text(0.2, y, k, fontsize=9.5, fontweight="bold", color=CH); ax.text(1.1, y, d, fontsize=9, color=CH)
    ax.text(5.9, y, r, fontsize=8.5, color=CH); ax.text(9.4, y, st, fontsize=9.5, color=TEAL if st == "met" else CORAL, fontweight="bold")
save(fig, "ch33-fig09-scoreboard")
