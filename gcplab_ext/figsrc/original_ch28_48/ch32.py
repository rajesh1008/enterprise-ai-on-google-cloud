import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
D = json.load(open("/workspace/book/lab/gcplab/runs/ch32_observe.json"))
H = D["hops"]
svc = {0: "intake API", 1: "intake API", 2: "Pub/Sub", 3: "Workflows", 4: "function", 5: "Document AI", 6: "gateway",
       7: "MCP server", 8: "A2A", 9: "Gemini", 10: "function", 11: "Cloud Tasks", 12: "case system", 13: "Teams"}
depth = [0, 1, 1, 2, 3, 3, 3, 3, 3, 4, 3, 3, 3, 3]
cols = [IND, IND, G1, TEAL, TEAL, SKY, CORAL, LAV, LAV, LAV, TEAL, SKY, IND, IND]

def waterfall(ax, split_at=None, title=""):
    start = 0.0
    for i, hp in enumerate(H):
        dur = 0.6 if i < 4 else 0.45
        c = cols[i] if (split_at is None or i < split_at) else cols[i]
        y = len(H) - i
        ax.barh(y, dur + (0.3 if i == 9 else 0), left=start + depth[i] * 0.3, color=c, alpha=0.85 if (split_at is None or i < split_at) else 0.45)
        ax.text(start + depth[i] * 0.3 + dur + 0.35, y, f"{hp}  ({svc[i]})", va="center", fontsize=7.5)
        start += 0.35
    ax.set_yticks([]); ax.set_xticks([]); ax.set_xlim(0, 13)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_title(title, fontsize=9, loc="left")

# Fig 1 (sidebar): fourteen hops, one trace id
fig, ax = plt.subplots(figsize=(9.6, 4.8))
waterfall(ax, title="Fourteen hops, one trace identifier: HAL-LTR-0040 after the fix (trace 1 of 48)")
save(fig, "ch32-fig01-fourteen-hops")

# Fig 2: the split
fig, axs = plt.subplots(1, 2, figsize=(10, 4.2), gridspec_kw={"width_ratios": [1, 2.2]})
for ax in axs:
    ax.set_yticks([]); ax.set_xticks([])
    for s in ax.spines.values(): s.set_visible(False)
axs[0].barh([2, 1], [0.6, 0.6], left=[0, 0.3], color=IND, height=0.3); axs[0].set_xlim(0, 3); axs[0].set_ylim(0, 3)
axs[0].text(0, 2.6, "Trace A: HAL-LTR-0024\n2 spans, ends at publish", fontsize=8.5)
for i, hp in enumerate(H[:2]): axs[0].text(1.0, 2 - i, hp, fontsize=7.5, va="center")
for i, hp in enumerate(H[2:]):
    y = 12 - i; axs[1].barh(y, 0.45, left=depth[i + 2] * 0.3, color=cols[i + 2], alpha=0.85)
    axs[1].text(depth[i + 2] * 0.3 + 0.6, y, hp, fontsize=7.5, va="center")
axs[1].set_xlim(0, 6); axs[1].set_ylim(0, 14.2)
axs[1].text(0, 13.5, "Trace B: a new root at pubsub.deliver, 12 spans, no link to A", fontsize=8.5, color=CORAL)
fig.suptitle("Old image, tracing off in the Pub/Sub publisher: one case, two traces", fontsize=9.5, x=0.02, ha="left")
save(fig, "ch32-fig02-split")

# Fig 3: completeness
C = D["completeness"]
fig, ax = plt.subplots(figsize=(8, 3))
for i, (k, lab) in enumerate([("injected_old_image", "one of three intake instances on an old image"), ("fixed_propagation", "application injects traceparent itself")]):
    ax.barh(i, C[k]["connected"], color=TEAL); ax.barh(i, C[k]["split"], left=C[k]["connected"], color=CORAL)
    ax.text(1, i, f"{C[k]['connected']} connected", va="center", color="white", fontsize=8.5)
    if C[k]["split"]: ax.text(C[k]["connected"] + 1, i, f"{C[k]['split']} split", va="center", color="white", fontsize=8.5)
ax.set_yticks([0, 1]); ax.set_yticklabels(["injected", "fixed"]); ax.set_xlim(0, 48); ax.set_xlabel("cases with one connected 14-hop trace (of 48 letters)")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch32-fig03-completeness")

# Fig 4: what to record per hop
rows = [["Every span", "halcyon.case_id, service, version, input and output hashes", "span attributes"],
        ["Model call", "gen_ai.* attributes, prompt id and version, model, tokens, finish reason", "span attributes, inference event"],
        ["Model content", "messages, system instruction, tool definitions (redacted)", "capsule in Cloud Storage, hash on the span"],
        ["Tool call", "tool name, arguments hash, result hash, latency, error", "span attributes; payload in capsule"],
        ["Decision", "route, rule or model that set it, reviewer", "structured log with trace id"],
        ["Message hop", "traceparent in message attributes or headers", "propagated by the application"]]
fig, ax = plt.subplots(figsize=(9.8, 3.2)); ax.axis("off")
t = ax.table(cellText=rows, colLabels=["Where", "What is recorded", "Where it lives"], loc="center", cellLoc="left", colWidths=[0.16, 0.52, 0.32])
t.auto_set_font_size(False); t.set_fontsize(8); t.scale(1, 1.55)
for (r, c), cell in t.get_celld().items():
    cell.set_edgecolor(G1)
    if r == 0: cell.set_facecolor("#E8EAF6")
save(fig, "ch32-fig04-what-to-record")

# Fig 5: replay modes
fig, ax = canvas(9.6, 4.2, 10, 5)
modes = [("Mode 1: full mock", "model and tool responses served\nfrom the capsule; code re-executed", TEAL, "48/48 identical (executed)"),
         ("Mode 2: counterfactual", "one recorded response replaced;\nthe rest from the capsule", LAV, "HAL-LTR-0024 (executed)"),
         ("Mode 3: tools live", "model from the capsule; tools against\na test copy of the systems", SKY, "design"),
         ("Mode 4: model live", "re-call the pinned model;\nexpect run-to-run variance", CORAL, "design (no credentials)")]
for i, (a, b, c, d) in enumerate(modes):
    x = 0.2 + i * 2.45
    box(ax, x, 2.2, 2.25, 2.2, f"{a}\n\n{b}", c, fs=7.6)
    ax.text(x + 1.12, 1.7, d, ha="center", fontsize=8, color=CH)
ax.annotate("", xy=(9.8, 1.1), xytext=(0.2, 1.1), arrowprops=dict(arrowstyle="-|>", color=G1, lw=1.4))
ax.text(5, 0.6, "more realistic, less reproducible", ha="center", fontsize=8, color=CH)
save(fig, "ch32-fig05-replay-modes")

# Fig 6: counterfactual diff
cf = D["counterfactual"]["diverging_hops"]
fig, ax = plt.subplots(figsize=(9.6, 2.2))
vals = np.array([[1 if hp in cf else 0 for hp in H]])
ax.imshow(vals, cmap=matplotlib.colors.ListedColormap(["#E0F2F1", "#FBE9E7"]), aspect="auto")
ax.set_xticks(range(len(H))); ax.set_xticklabels([hp.split(" ")[0].replace("gen_ai.chat", "gen_ai") for hp in H], rotation=40, ha="right", fontsize=7)
ax.set_yticks([0]); ax.set_yticklabels(["HAL-LTR-0024"])
ax.set_title("Counterfactual replay: model output set to 'lock'. Red hops change; the route becomes 'control'", fontsize=9, loc="left")
save(fig, "ch32-fig06-counterfactual")

# Fig 7: dashboards
rows = [["Engineers", "latency by hop, errors, retries, orphan roots, span drop rate", "minutes"],
        ["Operations (Priya)", "cases by route and age, reviewer queue, severe-route mismatches", "hours"],
        ["Risk and model risk (Daniel)", "decision mix by version, overrides, evaluation and shadow metrics", "weekly"],
        ["Audit (Grace)", "sample of cases with full trace, capsule hash and replay result", "on request"]]
fig, ax = plt.subplots(figsize=(9.6, 2.6)); ax.axis("off")
t = ax.table(cellText=rows, colLabels=["Audience", "What they see", "Cadence"], loc="center", cellLoc="left", colWidths=[0.24, 0.6, 0.16])
t.auto_set_font_size(False); t.set_fontsize(8.2); t.scale(1, 1.6)
for (r, c), cell in t.get_celld().items():
    cell.set_edgecolor(G1)
    if r == 0: cell.set_facecolor("#E8EAF6")
save(fig, "ch32-fig07-dashboards")

# Fig 8: retention tiers
fig, ax = plt.subplots(figsize=(9.2, 2.8))
tiers = [("Cloud Trace spans (_Trace bucket)", 30, SKY), ("Cloud Logging _Default (project)", 30, TEAL),
         ("Halcyon log bucket (custom retention)", 400, IND), ("Run capsules, Cloud Storage with retention policy", 2557, LAV)]
for i, (n, d, c) in enumerate(tiers):
    ax.barh(i, d, color=c); ax.text(d * 1.08, i, f"{n}: {d} days" if d < 2557 else f"{n}: 7 years (Halcyon choice)", va="center", fontsize=8)
ax.set_xscale("log"); ax.set_yticks([]); ax.set_xlabel("retention (days, log scale)"); ax.set_xlim(10, 60000)
for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
save(fig, "ch32-fig08-retention")

# Fig 9: scoreboard
items = [("OB-1", "Cases with one connected trace across all hops", "48/48 after fix (32/48 injected)", "met"),
         ("OB-2", "Orphan roots detected and alarmed", "16 found in the injected run", "met"),
         ("OB-3", "Cases replayable from capsule (mode 1)", "48/48 identical", "met"),
         ("OB-4", "Failed case explained to a hop", "HAL-LTR-0024: letter-reader", "met"),
         ("OB-5", "Model-live replay (mode 4)", "not run: no credentials", "open"),
         ("OB-6", "Traces exported to Cloud Trace in europe-west2", "design only", "open")]
fig, ax = canvas(10, 4.4, 10, 6.6)
for i, (k, d, r, st) in enumerate(items):
    y = 5.9 - i * 1.0
    ax.text(0.2, y, k, fontsize=9.5, fontweight="bold", color=CH); ax.text(1.0, y, d, fontsize=9, color=CH)
    ax.text(5.9, y, r, fontsize=8.5, color=CH); ax.text(9.4, y, st, fontsize=9.5, color=TEAL if st == "met" else CORAL, fontweight="bold")
save(fig, "ch32-fig09-scoreboard")
print("done")
