"""Chapter 45 figures, from runs/ch45_yearend.json (Halcyon is synthetic; every record is simulated or illustrative)."""
import json, sys
sys.path.insert(0, "/workspace/book/figsrc"); sys.path.insert(0, "/workspace/book/lab/gcplab")
from common import *
import numpy as np
plt.rcParams["text.parse_math"] = False
R = json.load(open("/workspace/book/lab/gcplab/runs/ch45_yearend.json")); D = R["detail"]
from gcplab.yearend import report as P

# Fig 1: the five properties and the scoreboard, day one and year end
fig, ax = canvas(12, 5.6, 12, 6.2)
ax.text(0.1, 5.95, "Chapter 1's five properties, day one and year end (synthetic program records)", fontsize=10.5, fontweight="bold")
rows = [("A principal", "agents designed / live", "7 / 0", "7 designed; 4 live, 3 became code", IND),
        ("Inside the boundary", "BF-1 open findings", "1", "0 open; 10 opened and closed;\n1 accepted exception (EXC-003)", CORAL),
        ("Through one door", "model calls through the gateway", "none built", "every model call in the ledger", TEAL),
        ("Under evaluation", "EC-1 model steps covered", "0 of 7 agents", "9 of 10 steps fully;\nN-linker one run only", LAV),
        ("With a cost per case", "CPC-1 KYC fully loaded", "unknown", "$0.117, 58 percent below\nChapter 33's first measurement", SKY),
        ("And a way out", "EX portability runs", "3 of 6 properties", "passed in 2 of 4 quarters;\none not run, one failed", G1)]
ax.text(0.2, 5.4, "Property", fontsize=9, fontweight="bold"); ax.text(2.9, 5.4, "Measure", fontsize=9, fontweight="bold")
ax.text(6.0, 5.4, "Day one", fontsize=9, fontweight="bold"); ax.text(8.2, 5.4, "Year end", fontsize=9, fontweight="bold")
for i, (p, m, d, y, c) in enumerate(rows):
    yy = 4.6 - i * 0.82
    box(ax, 0.15, yy, 2.5, 0.65, p, c, fs=8.5, bold=True)
    ax.text(2.9, yy + 0.32, m, fontsize=8.5, va="center")
    ax.text(6.0, yy + 0.32, d, fontsize=8.5, va="center", color=CORAL)
    ax.text(8.2, yy + 0.32, y, fontsize=8.5, va="center", color=TEAL)
save(fig, "ch45-fig01-five-properties")

# Fig 2: boundary findings
ob = D["boundary"]["open_by_week"]
fig, ax = plt.subplots(figsize=(10, 3.6))
ax.step(range(len(ob)), ob, where="post", color=CORAL, lw=2)
ax.axvline(31, color=IND, ls="--"); ax.text(31.3, max(ob) + 0.2, "production week 1", color=IND, fontsize=8)
ax.set_xlabel("program week"); ax.set_ylabel("open findings"); ax.set_yticks(range(0, max(ob) + 2)); ax.set_ylim(0, max(ob) + 0.8)
ax.set_title("BF-1: open data-boundary findings by week; ten opened, ten closed, none open at year end (synthetic register)", fontsize=9.5)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch45-fig02-boundary-findings")

# Fig 3: lead time
lt = D["lead_time"]
names = list(lt["per_agent_days"]) + list(lt["changes_days"]); vals = list(lt["per_agent_days"].values()) + list(lt["changes_days"].values())
cols = [IND] * len(lt["per_agent_days"]) + [TEAL] * len(lt["changes_days"])
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.barh(range(len(names)), vals, color=cols); ax.set_xscale("log"); ax.invert_yaxis()
ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=8)
ax.axvline(lt["reference_class_median_days"], color=CORAL, ls="--"); ax.text(lt["reference_class_median_days"] * 1.03, len(names) - 0.6, "2025 reference class\nmedian 157.5 days", color=CORAL, fontsize=8)
for i, v in enumerate(vals): ax.text(v * 1.05, i, f"{v}", va="center", fontsize=8)
ax.set_xlabel("days from decision to production (log scale)")
from matplotlib.ticker import FixedLocator, FixedFormatter
ax.xaxis.set_major_locator(FixedLocator([1, 3, 10, 30, 100, 300])); ax.xaxis.set_major_formatter(FixedFormatter(["1", "3", "10", "30", "100", "300"])); ax.xaxis.set_minor_locator(FixedLocator([]))
ax.set_title("LT-1: agents (indigo) took months; changes to live steps (teal) took days (synthetic)", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch45-fig03-lead-time")

# Fig 4: cost waterfall
st = D["cost"]["steps"]
fig, ax = plt.subplots(figsize=(10.5, 4.2))
prev = st[0][1]; ax.bar(0, prev, color=G1)
ax.text(0, prev + 0.004, f"${prev:.3f}", ha="center", fontsize=8)
for i, (lab_, v) in enumerate(st[1:], start=1):
    d = v - prev; ax.bar(i, d, bottom=prev, color=TEAL if d < 0 else CORAL)
    ax.text(i, max(prev, v) + 0.004, f"{d:+.3f}", ha="center", fontsize=8); prev = v
ax.bar(len(st), prev, color=IND); ax.text(len(st), prev + 0.004, f"${prev:.3f}", ha="center", fontsize=8)
import textwrap
labels = ["Chapter 33\nfirst measure"] + ["\n".join(textwrap.wrap(s[0], 14)) for s in st[1:]] + ["year end"]
ax.set_xticks(range(len(st) + 1)); ax.set_xticklabels(labels, fontsize=7.2)
ax.set_ylabel("fully loaded USD per KYC case"); ax.set_ylim(0, 0.32)
ax.set_title("CPC-1: $0.277 to $0.117 per KYC case, down 58 percent; variable cost alone fell 35 percent (illustrative)", fontsize=9.5, pad=14)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch45-fig04-cost-waterfall")

# Fig 5: cost per case against volume
vol = np.arange(500, 12001, 100); pc = [P.per_case_at_volume(v) for v in vol]
var = D["cost"]["final_components"]["variable_per_case"]
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.plot(vol, pc, color=IND, lw=2, label="fully loaded per case, year-end design")
ax.axhline(var * 1.05, color=TEAL, ls="--", label="variable plus shadow sample (floor)")
for v, t in ((1725, "Chapter 33\nvolume"), (2100, "year end")):
    ax.plot(v, P.per_case_at_volume(v), "o", color=CORAL); ax.text(v + 150, P.per_case_at_volume(v) + 0.005, t, fontsize=8, color=CORAL)
ax.set_xlabel("cases a month"); ax.set_ylabel("USD per case"); ax.set_ylim(0, 0.25); ax.legend(frameon=False, fontsize=8)
ax.set_title("Most of the fall in cost per case comes from volume over fixed items, not from cheaper calls (illustrative)", fontsize=9.5)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch45-fig05-cost-volume")

# Fig 6: portability by quarter
runs = D["portability"]["runs"]
fig, ax = canvas(11, 3.6, 11, 3.8)
ax.text(0.1, 3.55, "Portability test by quarter: the five checks of Chapter 5 (P1 code identical, P2 no new severe errors,\nP3 accuracy intervals overlap, P4 agreement at or over threshold, P5 cost and latency recorded)", fontsize=9.5, fontweight="bold", va="top")
for i, r in enumerate(runs):
    x = 0.3 + i * 2.7
    if r["passed"] is None: c, t = G1, f"Quarter {r['quarter']}: not run\nthe KYC build took\nthe quarter's slot"
    elif r["passed"]: c, t = TEAL, f"Quarter {r['quarter']}: passed\n{r['step']}\nP4 {r['P4']}" + ("\nexecuted" if r.get("executed") else "\nsimulated")
    else: c, t = CORAL, f"Quarter {r['quarter']}: failed P2\n{r['step']}\n{r['severe_new_b']} new severe errors\nsimulated"
    box(ax, x, 0.4, 2.4, 1.9, t, c, fs=8)
save(fig, "ch45-fig06-portability")

# Fig 7: the value ledger
v = D["value"]
fig, ax = canvas(11, 4.2, 11, 4.6)
ax.text(0.1, 4.35, "The value ledger: five kinds of benefit, each with its evidence or none (synthetic)", fontsize=10.5, fontweight="bold")
items = [("Capacity released", f"{v['capacity_released_hours_month']} reviewer hours a month\n(about {v['fte_equivalent']} people)", "review records, time study", TEAL),
         ("Work displaced", "backlog and notice reviews\nabsorbed the hours", "allocation record", TEAL),
         ("Cash saving", "none evidenced\n(slide claimed GBP 420,000)", "slide only: refused", CORAL),
         ("Revenue", "none claimed", "", G1),
         ("Risk reduction", "0 open findings; 0 letters\nwithout approval; notice control", "registers, traces", IND)]
for i, (a, b, c, col) in enumerate(items):
    x = 0.2 + i * 2.15
    box(ax, x, 1.9, 1.95, 1.9, f"{a}\n\n{b}", col, fs=7.8)
    ax.text(x + 0.97, 1.6, c, ha="center", fontsize=7.6, color=CH)
ax.text(0.2, 0.6, "The year-end check refused one proposed metric, the cash saving, because its only source was a business-case slide.", fontsize=8.5)
save(fig, "ch45-fig07-value-ledger")

# Fig 8: next flows, gate then score
nf = D["next_flows"]["candidates"]
fig, ax = plt.subplots(figsize=(10.5, 4.0))
names = [c["flow"] for c in nf]; scores = [c["score"] if c["score"] is not None else 0 for c in nf]
cols = [TEAL if c["flow"] in D["next_flows"]["next_three"] else (LAV if c["flow"] in D["next_flows"]["deferred"] else CORAL) for c in nf]
ax.barh(range(len(nf)), scores, color=cols); ax.invert_yaxis()
ax.set_yticks(range(len(nf))); ax.set_yticklabels(names, fontsize=8.5)
for i, c in enumerate(nf):
    ax.text(max(scores[i], 0) + 1, i, f"{c['score']}" if c["score"] is not None else "failed gate: " + ", ".join(c["failed_gates"]), va="center", fontsize=8)
ax.set_xlim(0, 110); ax.set_xlabel("score after the gates (0 to 100)")
ax.set_title("Year two: gate, then score. Teal chosen; lavender deferred (no labeled set); coral cancelled (illustrative)", fontsize=9.5)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch45-fig08-next-flows")
print("ok")
