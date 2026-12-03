"""Chapter 42 figures, drawn from runs/ch42_golive.json (Halcyon is synthetic; the week is simulated)."""
import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
plt.rcParams["text.parse_math"] = False
R = json.load(open("/workspace/book/lab/gcplab/runs/ch42_golive.json"))
C = R["configs"]; A = C["as_run"]
days = ["1", "2", "3", "4", "5"]; dl = ["Day 1\nMon", "Day 2\nTue", "Day 3\nWed", "Day 4\nThu", "Day 5\nFri"]

# Fig 1: what went live
fig, ax = canvas(11.5, 4.4, 11.5, 5.8)
ax.set_ylim(0.5, 5.8)
ax.text(0.1, 5.55, "What went live: one stratum acted on, every case still approved by a person", fontsize=10.5, fontweight="bold")
box(ax, 0.2, 3.6, 2.4, 1.2, "KYC refresh and\nonboarding cases\n(scheduled + backlog)", SKY, fs=8.5)
box(ax, 3.2, 3.9, 2.8, 1.3, "Standard retail\nLIMITED PRODUCTION\nagents' work is acted on", TEAL, fs=8.5, bold=True, fill=0.2)
box(ax, 3.2, 1.9, 2.8, 1.3, "Joint, sole trader,\nnon-UK documents, PEP\nSHADOW: agents run,\npeople do the work", G1, fs=8)
arrow(ax, 2.6, 4.3, 3.2, 4.5); arrow(ax, 2.6, 4.0, 3.2, 2.7)
box(ax, 6.6, 3.9, 2.2, 1.3, "Reviewer approves\nEVERY case (HR1)\n~6 min a pack", CORAL, fs=8.5, fill=0.15)
box(ax, 6.6, 1.9, 2.2, 1.3, "Reviewer works the\ncase by hand\n~30 min", CORAL, fs=8.5, fill=0.08)
arrow(ax, 6.0, 4.55, 6.6, 4.55); arrow(ax, 6.0, 2.55, 6.6, 2.55)
box(ax, 9.3, 3.9, 2.0, 1.3, "Letter sent only\nafter approval\n(S14)", IND, fs=8.5)
box(ax, 9.3, 1.9, 2.0, 1.3, "Agent output kept\nfor comparison,\nnever sent", G1, fs=8)
arrow(ax, 8.8, 4.55, 9.3, 4.55); arrow(ax, 8.8, 2.55, 9.3, 2.55)
ax.text(0.2, 1.2, "Straight-through completion: OFF (ADR-041). The exit rule of Chapter 31 fired for standard retail only.", fontsize=8.8, color=CH)
ax.text(0.2, 0.8, "Volumes, review times and staffing are illustrative; the week is simulated.", fontsize=8.5, color=CH, style="italic")
save(fig, "ch42-fig01-what-went-live")

# Fig 2: volume by day
fig, ax = plt.subplots(figsize=(9, 4.2))
sched = [A["daily"][d]["cases"] - A["daily"][d]["backlog"] for d in days]
back = [A["daily"][d]["backlog"] for d in days]
ax.bar(dl, sched, color=IND, label="scheduled cases (all strata)")
ax.bar(dl, back, bottom=sched, color=SKY, label="standard retail backlog released by operations")
for i, d in enumerate(days):
    ax.text(i, sched[i] + back[i] + 8, str(sched[i] + back[i]), ha="center", fontsize=9)
ax.set_ylabel("cases entering the flow"); ax.set_ylim(0, 560)
ax.legend(frameon=False, fontsize=8.5, loc="upper left")
ax.set_title(f"Week one: {sum(sched) + sum(back):,} cases; days 2-3 released in slices of ten, day 4 released 400 at once", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch42-fig02-week-volume")

# Fig 3: day 4 minutes
rows = R["day4_minutes_1400_1530"]
mins = [r[0] for r in rows]; ok = [r[1] for r in rows]; bad = [r[2] for r in rows]
fig, ax = plt.subplots(figsize=(11, 4.4))
x = np.array(mins) - 14 * 60
ax.bar(x, ok, color=TEAL, width=0.9, label="queries accepted (200)")
ax.bar(x, bad, bottom=ok, color=CORAL, width=0.9, label="queries refused (429)")
ax.axhline(90, color=CH, ls="--", lw=1); ax.text(62, 93, "granted quota: 90 per minute (default)", fontsize=8.5)
ax.axhline(216, color=LAV, ls=":", lw=1.2); ax.text(62, 219, "what the pacing setting needed: 36 cases x 6 = 216", fontsize=8.5, color=LAV)
for t, lab, y in [(20.1, "14:20 batch of 400 released", 245), (23, "14:23 on-call paged", 200), (31, "14:31 batch has passed through", 165), (41, "14:41 pacing cut to 12 a minute", 130)]:
    ax.axvline(t, color=G1, lw=1); ax.text(t + 0.4, y, lab, fontsize=8, color=CH)
ax.set_xlim(0, 90); ax.set_ylim(0, 260)
ax.set_xticks(range(0, 91, 10)); ax.set_xticklabels([f"14:{m:02d}" if m < 60 else f"15:{m - 60:02d}" for m in range(0, 91, 10)])
ax.set_ylabel("Agent Runtime queries per minute"); ax.legend(frameon=False, fontsize=8.5, loc="upper right")
ax.set_title("Day four, 14:00-15:30 (simulated): the quota is a ceiling per minute, so the refusals arrive in two bursts", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch42-fig03-day4-minutes")

# Fig 4: day 4 at a glance, as run vs no redrive vs no ladder
fig, axs = plt.subplots(1, 3, figsize=(11.5, 3.9))
names = [("planned", "quota approved\nbefore go-live"), ("as_run", "as run\n(ladder + redrive)"), ("as_run_no_redrive", "ladder,\nno redrive"), ("no_ladder", "no ladder\n(retries only)"), ("granted_pacing", "pacing from\ngranted quota")]
cols = [TEAL, CORAL, LAV, CH, SKY]
for k, (metric, title, fmt) in enumerate([("GL-1 decided within 8 working hours", "GL-1 decided within 8 working hours", "{:.0%}"), ("GL-6 model steps at R0", "GL-6 model steps at R0", "{:.0%}"), ("GL-4 cost per case usd", "GL-4 cost per case (plan $0.0602)", "${:.4f}")]):
    ax = axs[k]
    v = [C[n]["daily"]["4"][metric] for n, _ in names]
    ax.barh(range(len(names)), v, color=cols)
    for i, val in enumerate(v): ax.text(val, i, " " + fmt.format(val), va="center", fontsize=8)
    ax.set_yticks(range(len(names))); ax.set_yticklabels([l for _, l in names] if k == 0 else [""] * len(names), fontsize=8)
    ax.set_title(title, fontsize=9); ax.invert_yaxis(); ax.set_xlim(0, max(v) * 1.45)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.suptitle("Day four under five configurations (simulated): the cheapest line is the worst week", fontsize=10.5)
save(fig, "ch42-fig06-day4-configs")

# Fig 5: rung use on day 4
import gzip
spans = [json.loads(l) for l in gzip.open("/workspace/book/lab/gcplab/runs/ch42_records/as_run_spans.jsonl.gz", "rt")]
steps = ["S02", "S03", "S03D", "S06", "S12", "SUP"]
cnt = {s: {r: 0 for r in ("R0", "R1", "R2", "R3")} for s in steps}
for s in spans:
    if s["step"] in cnt and 3 * 86400 + 14 * 3600 <= s["start"] < 3 * 86400 + 15 * 3600 and not s.get("redrive"):
        cnt[s["step"]][s["rung"]] += 1
fig, ax = plt.subplots(figsize=(9.5, 4.2))
left = np.zeros(len(steps))
for r, col, lab in [("R0", TEAL, "R0 full agent step"), ("R1", SKY, "R1 low-thinking configuration"), ("R2", LAV, "R2 rules on Cloud Run"), ("R3", CORAL, "R3 a person does the step")]:
    v = np.array([cnt[s][r] for s in steps]); ax.barh(steps, v, left=left, color=col, label=lab); left += v
ax.invert_yaxis(); ax.set_xlabel("step executions, day four 14:00-15:00 (first pass, before the redrive)")
ax.legend(frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=4)
print("rungs", cnt)
ax.set_title("The ladder in use: rules carried S02 and S03, R1 carried most drafting, documents and media went to people", fontsize=10)
for s_ in ("top", "right"): ax.spines[s_].set_visible(False)
save(fig, "ch42-fig05-ladder-in-use")

# Fig 6: daily scoreboard
fig, ax = plt.subplots(figsize=(9.5, 4.3))
for metric, col, lab in [("GL-1 decided within 8 working hours", TEAL, "GL-1 decided within 8 working hours"), ("GL-6 model steps at R0", CORAL, "GL-6 model steps at R0"), ("GL-5 complete traces", IND, "GL-5 complete traces")]:
    ax.plot(dl, [A["daily"][d][metric] for d in days], marker="o", color=col, label=lab, lw=2)
nr = C["as_run_no_redrive"]
ax.plot(dl, [nr["daily"][d]["GL-1 decided within 8 working hours"] for d in days], marker="x", color=TEAL, ls="--", label="GL-1 if the held cases had not been re-run")
ax.axhline(0.95, color=G1, ls=":"); ax.text(4.05, 0.955, "target 95%", fontsize=8)
ax.set_ylim(-0.05, 1.1); ax.set_yticks([0, 0.25, 0.5, 0.75, 1]); ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
ax.legend(frameon=False, fontsize=8, loc="lower left")
ax.set_title("The go-live scoreboard falls on day four and recovers on day five (as run, simulated)", fontsize=10)
ax.text(0.0, 1.04, "GL-1 and GL-5 overlap at 100% on every day as run", fontsize=7.5, color=CH)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch42-fig07-scoreboard")

# Fig 7: quota timeline
fig, ax = canvas(11.5, 4.2, 11.5, 4.6)
ax.text(0.1, 4.35, "The quota request: sized correctly, filed in time, still pending when the pacing assumed it", fontsize=10.5, fontweight="bold")
ax.plot([0.5, 11.0], [2.4, 2.4], color=CH, lw=1.5)
ev = [(0.8, "Shadow week 5\nexit rule fires;\nrequest filed:\n90 -> 270 QPM", SKY), (3.2, "Go-live change\nsets pacing to\n36 cases/min\n(from 270)", CORAL), (5.4, "Days 1-3\nslices of ten:\npeaks stay\nunder 90", TEAL),
      (7.4, "Day 4, 14:20\n400 released at\nonce: 429s", CORAL), (9.6, "Day 5, 10:05\nrequest approved\n(simulated)", TEAL)]
for x, t, c in ev:
    ax.plot([x + 0.6], [2.4], "o", color=c, ms=10)
    box(ax, x, 2.75 if ev.index((x, t, c)) % 2 == 0 else 0.55, 1.35, 1.25, t, c, fs=7.5)
ax.text(0.5, 0.15, "Google's documentation: adjustment requests are subject to review, most by automated systems; a decision email follows. Times here are illustrative.", fontsize=7.8)
save(fig, "ch42-fig04-quota-timeline")

# Fig 8: replay and readiness
fig, ax = canvas(11.5, 4.8, 11.5, 5.2)
ax.text(0.1, 4.95, "Two habits from week one: replay the week from its records, and gate go-live on what was granted", fontsize=10.5, fontweight="bold")
box(ax, 0.2, 3.2, 2.2, 1.0, "Spans: one trace\nper case\n(Chapter 32)", IND, fs=8.5)
box(ax, 0.2, 1.8, 2.2, 1.0, "Gateway ledger:\nevery call, 200 or 429,\nwith cost", IND, fs=8.5)
box(ax, 3.0, 2.5, 2.2, 1.0, "Replay\n(reads records only)", LAV, fs=9, bold=True)
arrow(ax, 2.4, 3.7, 3.0, 3.1); arrow(ax, 2.4, 2.3, 3.0, 2.9)
box(ax, 5.8, 2.5, 2.1, 1.0, "Daily scoreboard\nGL-1 to GL-6", TEAL, fs=9)
arrow(ax, 5.2, 3.0, 5.8, 3.0)
ax.text(3.0, 2.05, f"Test: replay equals the simulator's truth\nin all {len(C)} configurations", fontsize=8)
zone(ax, 8.3, 0.9, 3.0, 3.7, "Readiness gate (RD)", CORAL)
for i, t in enumerate(["RD-1 pacing fits the granted\nquota with 20% headroom", "RD-2 nothing depends on a\nrequest still pending", "RD-3 bulk releases go through\nthe pacing queue", "RD-4 a breaker opening\npages on-call in 5 min"]):
    ax.text(8.5, 3.95 - i * 0.78, t, fontsize=8, va="top")
ax.text(0.2, 0.6, "As run, the gate fails on RD-1 and RD-2. The planned configuration and the granted-quota pacing both pass.", fontsize=8.5)
save(fig, "ch42-fig08-replay-and-gate")
print("ok")
