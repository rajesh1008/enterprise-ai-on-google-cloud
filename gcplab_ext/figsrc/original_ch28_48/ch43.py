"""Chapter 43 figures, drawn from runs/ch43_operate.json (Halcyon is synthetic; quality numbers and the week are simulated)."""
import json, sys, datetime as dt
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
plt.rcParams["text.parse_math"] = False
R = json.load(open("/workspace/book/lab/gcplab/runs/ch43_operate.json"))

# Fig 1: the operating loop
fig, ax = canvas(11.5, 5.0, 11.5, 5.6)
ax.text(0.1, 5.35, "Operating the flow: eight activities, each with an owner and a record", fontsize=10.5, fontweight="bold")
items = [(0.3, 3.4, "On-call\nrota of two, named\n(Sarah Lindell)", IND), (3.1, 3.4, "Runbooks\none per failure class\n(on-call engineer)", IND),
         (5.9, 3.4, "Monitoring\nper route, per version;\nsynthetic probes", TEAL), (8.7, 3.4, "Lifecycle check\nevery pinned model ID\n(James Whitfield)", CORAL),
         (8.7, 1.1, "Regression suite\ndeployment parameters;\njudge coverage (Daniel Hughes)", LAV), (5.9, 1.1, "Version change\nprobes, canary, rollback\n(ADR-043)", CORAL),
         (3.1, 1.1, "Communicating\nrisk, business, audit\n(Priya Raman, Fiona McAllister)", SKY), (0.3, 1.1, "Scoreboard\nOP-1 to OP-8, daily\nand weekly", TEAL)]
for x, y, t, c in items:
    box(ax, x, y, 2.5, 1.2, t, c, fs=8.3)
for (x1, y1), (x2, y2) in [((2.8, 4.0), (3.1, 4.0)), ((5.6, 4.0), (5.9, 4.0)), ((8.4, 4.0), (8.7, 4.0)), ((9.95, 3.4), (9.95, 2.3)),
                           ((8.7, 1.7), (8.4, 1.7)), ((5.9, 1.7), (5.6, 1.7)), ((3.1, 1.7), (2.8, 1.7)), ((1.55, 2.3), (1.55, 3.4))]:
    arrow(ax, x1, y1, x2, y2)
ax.text(0.3, 0.45, "The lifecycle check and the regression suite are the two added by this chapter; the rest extend Chapters 29, 32 and 42.", fontsize=8.5)
save(fig, "ch43-fig01-operating-loop")

# Fig 2: lifecycle timeline
L = R["lifecycle"]; asof = dt.date(2026, 11, 21)
order = ["gemini-2.5-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.8-flash", "gemini-4-argon"]
fig, ax = plt.subplots(figsize=(11, 3.9))
base = dt.date(2025, 6, 1)
def x(d): return (dt.date.fromisoformat(d) - base).days
for i, m in enumerate(order):
    v = L[m]; col = TEAL if v["europe_west2"] else G1
    ax.barh(i, x(v["retire"]) - x(v["release"]), left=x(v["release"]), color=col, height=0.5)
    ax.text(x(v["retire"]) + 8, i, f"{m}  (retire {v['retire']}{'' if v['tier'].startswith('GA, at') is False else ' or later'})", va="center", fontsize=8)
t = (asof - base).days
ax.axvline(t, color=CORAL, lw=1.5); ax.text(t + 4, 4.45, "21 Nov 2026", color=CORAL, fontsize=8)
ax.axvspan(t, t + 180, color=CORAL, alpha=0.07); ax.text(t + 60, -0.75, "180-day plan window", fontsize=8, color=CORAL)
ax.set_yticks([]); ax.set_ylim(-1, 4.8)
ticks = [dt.date(2025, 7, 1), dt.date(2026, 1, 1), dt.date(2026, 7, 1), dt.date(2027, 1, 1), dt.date(2027, 7, 1)]
ax.set_xticks([(d - base).days for d in ticks]); ax.set_xticklabels([d.strftime("%b %Y") for d in ticks])
ax.set_xlim(0, (dt.date(2028, 4, 1) - base).days)
ax.set_title("Model lifecycle as read on 21 November 2026. Teal: offered for ML processing in europe-west2; grey: not", fontsize=10)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
save(fig, "ch43-fig05-lifecycle")

# Fig 3: runbooks by failure class
fig, ax = canvas(11.5, 5.2, 11.5, 5.8)
ax.text(0.1, 5.55, "Runbooks by failure class: what tells you, what you do first, who decides", fontsize=10.5, fontweight="bold")
rows = [("RB-1 Capacity (429)", "breaker per dependency;\nquota alert at 70%", "lower pacing; stop bulk release;\nredrive later", "on-call"),
        ("RB-2 Dependency down (5xx)", "breaker per dependency;\nprobe failures", "ladder holds; check status page;\nno region change", "on-call"),
        ("RB-3 Model change (4xx on a\nnew version)", "per-route 4xx alert;\nprobe failure", "roll back the route (one flag);\nfix config; re-probe", "on-call, then\nJames Whitfield"),
        ("RB-4 Quality drift (200 OK)", "reviewer amendments; adjudication;\nweekly regression subset", "raise sampling; freeze changes;\nmodel risk review", "Daniel Hughes"),
        ("RB-5 Retirement or pin past date", "lifecycle check in the\nrelease pipeline, daily", "re-pin and revalidate\nbefore the date", "James Whitfield"),
        ("RB-6 Boundary (data leaves)", "perimeter and DLP alerts", "stop the route; incident\nunder the security plan", "Nadia Brooks")]
for i, (a, b, c, d) in enumerate(rows):
    y = 4.65 - i * 0.78
    box(ax, 0.2, y, 2.7, 0.66, a, CORAL if "change" in a or "Retirement" in a else IND, fs=7.8)
    box(ax, 3.1, y, 3.0, 0.66, b, TEAL, fs=7.6)
    box(ax, 6.3, y, 3.1, 0.66, c, LAV, fs=7.6)
    box(ax, 9.6, y, 1.7, 0.66, d, SKY, fs=7.6)
for x0, t in [(0.2, "Failure class"), (3.1, "What tells you"), (6.3, "First actions"), (9.6, "Decides")]:
    ax.text(x0, 5.38, t, fontsize=8.5, fontweight="bold")
save(fig, "ch43-fig02-runbooks")

# Fig 4: Tuesday's signals
days = {d["day"]: d for d in R["rollout"]["as_run"]}
tue = days["Tue"]
fig, axs = plt.subplots(1, 3, figsize=(11.5, 3.8))
axs[0].bar(["breaker\n(5 calls in 60 s)", "aggregate SLO\nfast burn", "per-route\n4xx alert", "16:00\nscoreboard"],
           [0, 0, 1, 1], color=[G1, G1, TEAL, CORAL])
axs[0].set_yticks([0, 1]); axs[0].set_yticklabels(["silent", "fires"]); axs[0].set_title("Which signal would have fired", fontsize=9)
axs[0].tick_params(axis="x", labelsize=7.5)
axs[1].bar(["calls to the\ncandidate", "refused\n(HTTP 400)"], [tue["candidate_runs"], tue["failed_to_R3"]], color=[LAV, CORAL])
axs[1].set_title(f"Tuesday canary: {tue['candidate_runs']} live runs, all refused", fontsize=9)
for i, v in enumerate([tue["candidate_runs"], tue["failed_to_R3"]]): axs[1].text(i, v + 0.1, str(v), ha="center")
axs[2].bar(["S06 at R0", "all model\nsteps at R0"], [tue["S06 at R0"] * 100, tue["model steps at R0"] * 100], color=[CORAL, IND])
axs[2].axhline(99, color=CH, ls="--", lw=1); axs[2].set_ylim(50, 101); axs[2].set_title("Tuesday, as run (%)", fontsize=9)
for i, v in enumerate([tue["S06 at R0"] * 100, tue["model steps at R0"] * 100]): axs[2].text(i, v + 0.4, f"{v:.1f}", ha="center")
for a in axs:
    for s in ("top", "right"): a.spines[s].set_visible(False)
fig.suptitle("Low traffic hides a broken version: seven failures in a day never trip a breaker or an aggregate burn alert (simulated)", fontsize=10)
save(fig, "ch43-fig03-low-traffic-signals")

# Fig 5: item-level flips by step
E = {r["step"]: r for r in R["suites"]["E deployment parameters, one fix"]["results"]}
steps = ["S02", "S03", "S03D", "S06", "S12", "SUP"]
fig, ax = plt.subplots(figsize=(10.5, 4.2))
xx = np.arange(len(steps)); w = 0.2
ax.bar(xx - 1.5 * w, [E[s]["positive_flips"] for s in steps], w, color=TEAL, label="fixed by the candidate")
ax.bar(xx - 0.5 * w, [E[s]["negative_flips"] for s in steps], w, color=CORAL, label="broken by the candidate")
ax.bar(xx + 0.5 * w, [E[s]["severe_incumbent"] for s in steps], w, color=G1, label="severe errors, incumbent")
ax.bar(xx + 1.5 * w, [E[s]["severe_candidate"] for s in steps], w, color=IND, label="severe errors, candidate")
ax.set_xticks(xx); ax.set_xticklabels([f"{s}\n{E[s]['gate']}" for s in steps])
ax.legend(frameon=False, fontsize=8, ncol=2)
ax.set_title("gemini-4-argon vs gemini-3.5-flash, item by item, after the one fix (simulated): gains and losses coexist on every step", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch43-fig04-item-flips")

# Fig 6: adoption cost
opts = R["suites"]["E deployment parameters, one fix"]["adoption"]
labels = ["plan (ADR-041)", "S06 only on Argon", "four passing steps", "all six steps"]
vals = [0.0602, opts["S06 only"]["cost_per_case"], opts["passing steps"]["cost_per_case"], opts["all six steps"]["cost_per_case"]]
fig, ax = plt.subplots(figsize=(9.5, 3.8))
ax.barh(labels, vals, color=[G1, TEAL, LAV, CORAL]); ax.invert_yaxis()
ax.axvline(0.0602 * 1.15, color=CH, ls="--", lw=1); ax.text(0.0602 * 1.15 + 0.002, 3.35, "plan + 15%", fontsize=8)
for i, v in enumerate(vals): ax.text(v + 0.002, i, f"${v:.4f}", va="center", fontsize=8.5)
ax.set_xlabel("cost per case, USD (list prices read 21 Nov 2026; token counts illustrative)")
ax.set_title("What moving to Gemini 4 Argon costs per case: only the agent step fits the budget", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch43-fig06-adoption-cost")

# Fig 7: week scoreboard
fig, ax = plt.subplots(figsize=(9.5, 4.0))
for name, col, lab, ls in [("as_run", CORAL, "as run: canary, no probes, daily scoreboard", "-"), ("route_alert", LAV, "per-route 4xx alert", "--"),
                           ("probes_first", TEAL, "probes before canary", ":")]:
    ds = R["rollout"][name]
    ax.plot([d["day"] for d in ds], [d["S06 at R0"] * 100 for d in ds], marker="o", color=col, ls=ls, label=lab, lw=2)
for d in R["rollout"]["as_run"]:
    ax.text(d["day"], 56, f"canary {int(d['canary_share'] * 100)}%" if d["canary_share"] else "", ha="center", fontsize=8)
ax.set_ylim(50, 104); ax.set_ylabel("S06 runs at R0 (%)"); ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(0.0, 0.3))
ax.set_title("The scoreboard falls on the version change and recovers after one fix (simulated)", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch43-fig07-week-scoreboard")

# Fig 8: the change path
fig, ax = canvas(12, 4.2, 12, 4.6)
ax.text(0.1, 4.35, "The change path for a model version, and where each of this chapter's failures is caught", fontsize=10.5, fontweight="bold")
st = [("Lifecycle\ncheck", "catches the\nretired judge", CORAL), ("Code regression\nwith deployment\nparameters", "catches MINIMAL\nand thinking_budget", CORAL),
      ("Regression suite\nitem-level, judge\ncoverage >= 95%", "catches the S12\nsevere regression", LAV), ("Model risk\nreview of\nnegative flips", "4 new S06\nmisses reviewed", LAV),
      ("Synthetic\nprobes", "would have caught\nTuesday", TEAL), ("Canary with\nper-route alert", "caps the damage\nat one case", TEAL), ("100% and\nretire the old\npin", "record in\nADR-043", IND)]
for i, (a, b, c) in enumerate(st):
    x0 = 0.2 + i * 1.68
    box(ax, x0, 2.2, 1.5, 1.4, a, c, fs=7.8)
    ax.text(x0 + 0.75, 1.7, b, ha="center", va="top", fontsize=7.4)
    if i: arrow(ax, x0 - 0.18, 2.9, x0, 2.9)
ax.text(0.2, 0.3, "As run, Halcyon's code regression used the harness's parameters, and it had no probes and no per-route alert; ADR-043 adds all three.", fontsize=8.5)
save(fig, "ch43-fig08-change-path")
print("ok")
