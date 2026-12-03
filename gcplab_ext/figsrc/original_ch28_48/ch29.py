import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
D = json.load(open("/workspace/book/lab/gcplab/runs/ch29_ladder_sim.json"))
S, A = D["summary"], D["arithmetic"]

# Fig 1: the ladder
fig, ax = canvas(9, 6.4, 10, 7.6)
rungs = [("R0  Full: gemini-3.5-flash, europe-west2", "aiplatform:europe-west2, case system", LAV),
         ("R1  Reduced: same model, low thinking, short output", "aiplatform:europe-west2, case system", LAV),
         ("R2  Deterministic: rules and templates on Cloud Run", "run:europe-west2, case system; clear letters only", TEAL),
         ("R3  Human only: reviewers in the case system", "case system, people", IND),
         ("R4  Off: intake held, every case waits for a person", "nothing; mailroom tracker and a page", CORAL)]
for i, (t, d, c) in enumerate(rungs):
    y = 6.3 - i * 1.35
    box(ax, 0.3 + i * 0.25, y, 5.6, 0.85, t, c, fs=9, bold=True)
    ax.text(6.3 + i * 0.25, y + 0.42, "needs: " + d, fontsize=8, va="center", color=CH)
    if i < 4:
        arrow(ax, 1.0 + i * 0.25, y, 1.25 + i * 0.25, y - 0.5, CORAL)
ax.text(0.2, 7.45, "Step down on: breaker open (errors > 30% or p95 > 20 s over 60 s), or a named dependency failing",
        fontsize=8.5, color=CORAL, va="top")
ax.text(0.2, 0.25, "Step up on: three healthy probes, one rung at a time, five minutes apart. Rungs skip any rung whose dependency is down.",
        fontsize=8.5, color=IND)
save(fig, "ch29-fig01-ladder")

# Fig 2: consumption options and where London stands
fig, ax = canvas(9, 5.4, 10, 6.4)
zone(ax, 0.2, 0.3, 4.6, 5.8, "Available in europe-west2 (London)", IND)
zone(ax, 5.1, 0.3, 4.7, 5.8, "global, us, eu only", G1)
box(ax, 0.5, 4.2, 4.0, 1.0, "Standard PayGo\nshared pool, no reservation;\n429 = pool contention", SKY)
box(ax, 0.5, 2.6, 4.0, 1.2, "Provisioned Throughput\nreserved GSUs; overage spills\nto PayGo unless dedicated header", IND)
box(ax, 0.5, 0.8, 4.0, 1.2, "Halcyon's ladder\nR1-R4 cover what\nthe quota cannot", TEAL, ls="--")
box(ax, 5.4, 4.2, 4.1, 1.0, "Priority PayGo\nheader-selected; downgrades\nto Standard on overflow", LAV)
box(ax, 5.4, 2.6, 4.1, 1.2, "gemini-3.1-flash-lite\nglobal endpoint only", CORAL)
box(ax, 5.4, 0.8, 4.1, 1.2, "eu multi-region\nexcludes the UK; needs a\nresidency exception", CORAL)
save(fig, "ch29-fig02-capacity")

# Fig 3: slow Tuesday, rung in use for each case (L3) and L0 silent failures
fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5.2), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
col = {"R0": LAV, "R1": "#B39DDB", "R2": TEAL, "R3": IND, "R4": CORAL}
for ax_, key, title in ((a1, "L0_slow_tuesday", "L0 no ladder"), (a2, "L3_slow_tuesday", "L3 dependency-aware ladder")):
    tl = D["timelines"][key]
    for t, r, o, m in tl:
        y = {"auto:R0": 0, "auto:R1": 1, "auto:R2": 2}.get(o, 3 if (o or "").startswith("person") else 4)
        c = CORAL if o == "error_table" else col.get(o.split(":")[1] if o and o.startswith("auto") else ("R3" if y == 3 else "R4"), G1)
        ax_.scatter(t, y, s=28, color=c, edgecolor="white", lw=0.4)
    for lo, hi, lab in ((10, 13, "latency x6, 10% 429s"), (14, 14.75, "80% 429s")):
        ax_.axvspan(lo, hi, color=CORAL, alpha=0.08)
        ax_.text((lo + hi) / 2, 4.35, lab, fontsize=7.5, ha="center", color=CORAL)
    ax_.set_yticks(range(5)); ax_.set_yticklabels(["R0", "R1", "R2", "person", "silent"]); ax_.set_ylim(-0.6, 4.8)
    ax_.set_title(f"{title}: {S[key]['silent_failures']} silent failures, {S[key]['within_sla']}/120 within target", fontsize=9.5, loc="left")
a2.set_xlabel("time of day (virtual hours)")
save(fig, "ch29-fig03-slow-tuesday")

# Fig 4: outcomes by configuration, slow Tuesday and case system outage
fig, axs = plt.subplots(1, 2, figsize=(9.4, 4.2), sharey=True)
parts = [("auto:R0", LAV, "R0"), ("auto:R1", "#B39DDB", "R1"), ("auto:R2", TEAL, "R2"), ("person", IND, "person"),
         ("held_visible", G1, "held"), ("silent_failures", CORAL, "silent")]
for ax_, scn in zip(axs, ("slow_tuesday", "case_down")):
    cfgs = ["L0", "L1", "L2", "L3"]
    bottom = np.zeros(4)
    for k, c, lab in parts:
        v = np.array([S[f"{g}_{scn}"][k] for g in cfgs])
        ax_.bar(cfgs, v, bottom=bottom, color=c, label=lab, edgecolor="white"); bottom += v
    ax_.set_title(scn.replace("_", " "), fontsize=10); ax_.spines[["top", "right"]].set_visible(False)
axs[0].set_ylabel("cases (of 120)"); axs[1].legend(fontsize=8, frameon=False, loc="lower right")
save(fig, "ch29-fig04-outcomes")

# Fig 5: the injection: a rung that needs the failed region
fig, axs = plt.subplots(1, 2, figsize=(9.4, 3.8))
lv = {"R0": 0, "R1": 1, "R2": 2, "R3": 3, "R4": 4}
for key, c, lab in (("L2_region_down", CORAL, "L2 one step at a time"), ("L3_region_down", TEAL, "L3 dependency-aware")):
    ch = S[key]["rung_changes"]; xs = [15.3]; ys = [0]
    for t, a, b, w in ch:
        xs += [t, t]; ys += [lv[a], lv[b]]
    xs.append(17.5); ys.append(ys[-1])
    axs[0].plot(xs, ys, color=c, lw=2, label=lab, drawstyle="default")
axs[0].axvspan(15.5, 16.5, color=CORAL, alpha=0.08); axs[0].invert_yaxis()
axs[0].set_yticks(range(5)); axs[0].set_yticklabels(list(lv)); axs[0].set_xlabel("hour"); axs[0].legend(fontsize=8, frameon=False)
axs[0].set_title("rung in use, region outage 15:30-16:30", fontsize=9.5)
keys = ["L2_regional", "L3_regional", "L2_case_down", "L3_case_down"]
vals = [S["L2_regional"]["failed_calls"], S["L3_regional"]["failed_calls"], S["L2_case_down"]["write_failures"], S["L3_case_down"]["write_failures"]]
axs[1].bar(["L2\nmodel", "L3\nmodel", "L2\nwrites", "L3\nwrites"], vals, color=[CORAL, TEAL, CORAL, TEAL])
for i, v in enumerate(vals):
    axs[1].text(i, v + 8, str(v), ha="center", fontsize=8.5)
axs[1].set_title("failed calls: regional outage (model), case system outage (writes)", fontsize=9)
axs[1].spines[["top", "right"]].set_visible(False)
save(fig, "ch29-fig05-injection")

# Fig 6: the test matrix
fails = ["latency x6", "429 storm", "aiplatform 503", "Cloud Run down", "case system down", "gateway refuses"]
rws = ["R0", "R1", "R2", "R3", "R4"]
M = np.array([[2, 2, 2, 0, 2, 2], [1, 2, 2, 0, 2, 2], [0, 0, 0, 2, 2, 0], [0, 0, 0, 0, 2, 0], [0, 0, 0, 0, 0, 0]])
fig, ax = plt.subplots(figsize=(8.6, 3.6))
from matplotlib.colors import ListedColormap
ax.imshow(M, cmap=ListedColormap([G2, "#F6C9BF", CORAL]), aspect="auto")
txt = {0: "works", 1: "degraded", 2: "fails"}
for i in range(5):
    for j in range(6):
        ax.text(j, i, txt[M[i, j]], ha="center", va="center", fontsize=8, color=CH)
ax.set_xticks(range(6)); ax.set_xticklabels(fails, fontsize=8.5); ax.set_yticks(range(5)); ax.set_yticklabels(rws)
ax.set_title("Each rung against each injected failure; every 'fails' cell needs a test that the ladder skips it", fontsize=9.5, loc="left")
save(fig, "ch29-fig06-test-matrix")

# Fig 7: multi-region arithmetic
fig, ax = plt.subplots(figsize=(8.6, 3.8))
lab = ["serial, one region", "one region + ladder", "two model regions", "case system at 99.95%\n+ ladder"]
caseup = 0.9995 * 0.9995 * 0.9995
vals = [A["serial_minutes_down_per_year"], A["ladder_minutes_unhandled_per_year"], A["two_regions_minutes_down_per_year"], round((1 - caseup) * 525600)]
ax.barh(lab, vals, color=[CORAL, TEAL, LAV, IND])
for i, v in enumerate(vals):
    ax.text(v + 20, i, f"{v:,} min/yr", va="center", fontsize=8.5)
ax.invert_yaxis(); ax.set_xlabel("minutes per year a letter cannot be handled (assumed availabilities, not commitments)")
ax.spines[["top", "right"]].set_visible(False)
save(fig, "ch29-fig07-arithmetic")

# Fig 8: scoreboard
fig, ax = canvas(9, 4.6, 10, 5.4)
rows = [("RS-1", "No silent failure under any injected failure", "0 silent, L2 and L3, 5 scenarios", "met"),
        ("RS-2", "Slow Tuesday replayed within target", "120/120 within 4 h (L3)", "met"),
        ("RS-3", "Fallback never leaves the UK", "100 attempts refused (L1); 0 in ladder", "met"),
        ("RS-4", "Ladder reaches a working rung in under 5 minutes", "R2 in 0 s regional; R4 in 1.9 min", "met"),
        ("RS-5", "R1 earns its place", "12 cases, then failed with R0", "open"),
        ("RS-6", "Every rung exercised in a test each quarter", "simulated only; no game day yet", "open")]
for i, (k, a, b, s) in enumerate(rows):
    y = 4.6 - i * 0.72
    c = TEAL if s == "met" else CORAL
    ax.text(0.2, y, k, fontsize=9, fontweight="bold", color=CH); ax.text(1.1, y, a, fontsize=8.8, color=CH)
    ax.text(6.0, y, b, fontsize=8.3, color=CH); ax.text(9.4, y, s, fontsize=9, color=c, fontweight="bold")
save(fig, "ch29-fig08-scoreboard")
print("done")
