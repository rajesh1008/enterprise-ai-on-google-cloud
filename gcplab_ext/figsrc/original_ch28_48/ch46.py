"""Chapter 46 figures, from runs/ch46_antipatterns.json and the catalog (Halcyon is synthetic; ratings are the author's judgment)."""
import json, sys, textwrap
sys.path.insert(0, "/workspace/book/figsrc"); sys.path.insert(0, "/workspace/book/lab/gcplab")
from common import *
import numpy as np
plt.rcParams["text.parse_math"] = False
R = json.load(open("/workspace/book/lab/gcplab/runs/ch46_antipatterns.json"))
from gcplab.antipatterns import catalogue as K
WC = {"design": IND, "ci": TEAL, "runtime": CORAL, "audit": LAV}
WL = {"design": "design review", "ci": "every build (CI)", "runtime": "runtime evidence", "audit": "periodic audit"}

# Fig 1: the catalog map
fig, ax = canvas(13, 7.4, 13, 7.6)
ax.text(0.1, 7.35, "Thirty anti-patterns in five groups, with the chapter whose control stops each (color: where it is usually caught)", fontsize=10.5, fontweight="bold")
for g, name in enumerate(K.GROUPS):
    x = 0.1 + g * 2.6
    ax.text(x + 1.22, 6.85, textwrap.fill(name, 18), ha="center", fontsize=9.5, fontweight="bold", va="center")
    for j, a in enumerate([a for a in K.AP if a[1] == g]):
        y = 5.7 - j * 1.05
        box(ax, x, y, 2.45, 0.9, f"{a[0]}  {textwrap.fill(a[2], 26)}\nCh {a[3]}", WC[a[7]], fs=8.2)
for i, (k, c) in enumerate(WC.items()):
    ax.add_patch(plt.Rectangle((0.2 + i * 2.6, 0.05), 0.3, 0.22, color=c, alpha=0.5)); ax.text(0.6 + i * 2.6, 0.16, WL[k], fontsize=8.5, va="center")
save(fig, "ch46-fig01-catalog")

# Fig 2: where caught
ca = R["caught_at"]
fig, ax = plt.subplots(figsize=(10, 3.8))
left = np.zeros(5)
for w in ("design", "ci", "runtime", "audit"):
    v = np.array([ca[g][w] for g in K.GROUPS]); ax.barh(range(5), v, left=left, color=WC[w], label=WL[w])
    for i, (l, x) in enumerate(zip(left, v)):
        if x: ax.text(l + x / 2, i, str(x), ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    left += v
ax.set_yticks(range(5)); ax.set_yticklabels(K.GROUPS); ax.invert_yaxis(); ax.set_xlabel("anti-patterns (six per group)")
ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.42), ncol=4, fontsize=8.5, frameon=False)
ax.set_title("Where each is usually caught first: eight at design review, thirteen in the build, nine only from evidence over time", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch46-fig02-where-caught")

# Fig 3: the bypass, ledger vs billing
runs = ["gcplab", "fork, guarded", "fork, guarded, after 20 canary cases"]
lab = ["kyc-refresh", "notice-intake", "complaints-intake\n(before canary)", "complaints-intake\n(20 canary cases)"]
led = [6 * 525, 6 * 490, 0, 80]; bil = [6 * 525, 6 * 490, 0, 120]
fig, ax = plt.subplots(figsize=(10, 3.9))
x = np.arange(4); ax.bar(x - 0.18, led, 0.36, color=TEAL, label="gateway ledger"); ax.bar(x + 0.18, bil, 0.36, color=CORAL, label="billing export")
ax.set_yscale("symlog", linthresh=10)
for i in range(4):
    ax.text(i - 0.18, max(led[i], 1) * 1.15, str(led[i]), ha="center", fontsize=8); ax.text(i + 0.18, max(bil[i], 1) * 1.15, str(bil[i]), ha="center", fontsize=8)
ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=8.5); ax.set_ylabel("model calls in a week (symmetric log)"); ax.set_ylim(0, 12000)
from matplotlib.ticker import FixedLocator, FixedFormatter
ax.yaxis.set_major_locator(FixedLocator([0, 10, 100, 1000, 10000])); ax.yaxis.set_major_formatter(FixedFormatter(["0", "10", "100", "1,000", "10,000"])); ax.yaxis.set_minor_locator(FixedLocator([]))
ax.legend(fontsize=8.5, frameon=False, loc="upper right")
ax.set_title("AP-21: the ledger and the bill agree where there is traffic; zero equals zero until a canary sends some (synthetic)", fontsize=9.5)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch46-fig03-bypass")

# Fig 4: missing-data evaluation, a timeline
fig, ax = canvas(11, 3.9, 11, 4.8); ax.set_ylim(0.75, 4.8)
ax.text(0.1, 4.55, "A metric-threshold alert when the data stops: what the missing-data setting does (Cloud Monitoring, as documented)", fontsize=10, fontweight="bold")
ax.plot([1.2, 5.5], [3.8, 3.8], color=TEAL, lw=5); ax.plot([5.5, 10.6], [3.8, 3.8], color=G1, lw=5, ls=(0, (2, 2)))
ax.text(1.2, 4.05, "data arriving (no violation)", fontsize=8.5, color=TEAL); ax.text(5.6, 4.05, "service stops emitting, or never started", fontsize=8.5, color=CH)
rows = [("Missing data empty\n(unspecified, the default)", "condition stays not met; no new alert", G1),
        ("Missing data treated as\nviolating (ACTIVE)", "behaves like a metric-absence condition; alert opens after the retest window", CORAL),
        ("Missing data treated as\nnot violating (INACTIVE)", "condition stays not met; open alerts close", G1)]
for i, (l, r, c) in enumerate(rows):
    y = 2.75 - i * 0.95
    box(ax, 0.1, y, 2.5, 0.75, l, c, fs=8)
    box(ax, 5.5, y, 5.1, 0.75, r, c, fs=8.2, fill=0.25 if c == CORAL else 0.08)
    arrow(ax, 2.65, y + 0.37, 5.45, y + 0.37, color=c)
save(fig, "ch46-fig04-missing-data")

# Fig 5: ten most expensive
me = R["most_expensive"]
fig, ax = plt.subplots(figsize=(10, 4.4))
names = [f"{m['id']} {m['name']}" for m in me]; sc = [m["score"] for m in me]
ax.barh(range(10), sc, color=[WC[next(a[7] for a in K.AP if a[0] == m["id"])] for m in me]); ax.invert_yaxis()
ax.set_yticks(range(10)); ax.set_yticklabels(names, fontsize=8)
for i, m in enumerate(me): ax.text(sc[i] + 1, i, f"{m['blast']} x {m['hidden']} x {m['undo']} = {m['score']}", va="center", fontsize=8)
ax.set_xlim(0, 100); ax.set_xlabel("blast x time hidden x cost to undo (author's ratings, 1 to 5 each)")
ax.set_title("The ten most expensive anti-patterns, by the author's ratings (color: where caught)", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch46-fig05-most-expensive")

# Fig 6: hidden vs undo
fig, ax = plt.subplots(figsize=(9, 5))
rng = np.random.default_rng(46)
for a in K.AP:
    jx, jy = rng.uniform(-0.32, 0.32, 2)
    ax.scatter(a[5] + jx, a[6] + jy, s=a[4] ** 2 * 14, color=WC[a[7]], alpha=0.6, edgecolor=CH, lw=0.5)
    ax.text(a[5] + jx, a[6] + jy, a[0][3:], ha="center", va="center", fontsize=6.5)
ax.set_xlabel("how long it usually stays hidden (1 to 5)"); ax.set_ylabel("cost to undo once found (1 to 5)")
ax.set_xlim(1.4, 5.6); ax.set_ylim(0.4, 4.6); ax.set_xticks([2, 3, 4, 5]); ax.set_yticks([1, 2, 3, 4])
ax.set_title("Hidden longest, hardest to undo: the anti-patterns in the top right need controls before go-live\n(bubble size: blast radius; color: where caught; author's ratings)", fontsize=9.5)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch46-fig06-hidden-undo")

# Fig 7: the four runs
su = R["summary"]; keys = list(su)
fig, ax = plt.subplots(figsize=(10, 3.8))
left = np.zeros(len(keys))
for st, c in (("PASS", TEAL), ("FAIL", CORAL), ("NO_EVIDENCE", G1)):
    v = np.array([su[k][st] for k in keys]); ax.barh(range(len(keys)), v, left=left, color=c, label=st.replace("_", " ").lower())
    for i, (l, x) in enumerate(zip(left, v)):
        if x: ax.text(l + x / 2, i, str(x), ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    left += v
ax.set_yticks(range(len(keys))); ax.set_yticklabels([textwrap.fill(k, 30) for k in keys], fontsize=8.5); ax.invert_yaxis()
ax.set_xlabel("checks (of 30)"); ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.45), ncol=3, fontsize=8.5, frameon=False)
ax.set_title("The checklist run four ways: four faults pass a naive checklist because the new service has had no traffic", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch46-fig07-four-runs")

# Fig 8: the checklist as review, when each runs
fig, ax = canvas(12, 4.4, 12, 4.6)
ax.text(0.1, 4.35, "The catalog as a review checklist: four moments, each with the checks that belong to it", fontsize=10.5, fontweight="bold")
stages = [("design", "Design review\nbefore build"), ("ci", "Every build\n(release gate)"), ("runtime", "Weekly, on evidence\n(with canary cases)"), ("audit", "Quarterly audit\n(internal audit samples)")]
for i, (w, lab_) in enumerate(stages):
    x = 0.2 + i * 2.95
    box(ax, x, 2.75, 2.6, 0.95, lab_, WC[w], fs=9, bold=True)
    ids = [a[0][3:] for a in K.AP if a[7] == w]
    ax.text(x + 1.3, 2.35, f"{len(ids)} checks", ha="center", fontsize=9, fontweight="bold", color=WC[w])
    ax.text(x + 1.3, 1.6, textwrap.fill("AP " + ", ".join(ids), 26), ha="center", va="center", fontsize=8.2)
    if i < 3: arrow(ax, x + 2.62, 3.22, x + 2.93, 3.22)
ax.text(6, 0.45, "A check with no evidence reports NO EVIDENCE, never PASS; a service with no traffic gets canary cases before its checks count.", ha="center", fontsize=8.8, color=CORAL)
save(fig, "ch46-fig08-review-moments")
print("ok")
