import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
from matplotlib.colors import ListedColormap
D = json.load(open("/workspace/book/lab/gcplab/runs/ch30_eval_harness.json"))
V, G = D["validation"], D["gate"]

# Fig 1 (Signature 16): the harness
fig, ax = canvas(9.6, 6.6, 10, 7.6)
zone(ax, 0.2, 0.3, 6.3, 7.0, "The harness (owned by Halcyon, runs in Cloud Build)", IND)
box(ax, 0.5, 5.9, 5.7, 0.8, "Unit and code checks: schema, rules, policy citation, next step\nevery commit, seconds, no model", IND, fs=8.5)
box(ax, 0.5, 4.6, 5.7, 0.9, "Component sets per agent: labeled cases, Wilson intervals,\nsevere errors counted apart, two repeats for run-to-run agreement", TEAL, fs=8.5)
box(ax, 0.5, 3.3, 5.7, 0.9, "Judged criteria: a judge validated against adjudicated human labels\non the current and the candidate's outputs", LAV, fs=8.5)
box(ax, 0.5, 2.0, 5.7, 0.9, "Flow tests: the spine end to end on synthetic cases;\nsimulated users only where the step is conversational", SKY, fs=8.5)
box(ax, 0.5, 0.6, 5.7, 1.0, "Release gate: every check named, thresholds in code,\ncorrected rates, baseline comparison, a person signs", CORAL, fs=8.5, bold=True)
zone(ax, 6.8, 0.3, 3.0, 7.0, "Agent Platform evaluation", G1)
box(ax, 7.0, 5.6, 2.6, 1.1, "User simulation\n(scenarios, max turns)", G1, fs=8)
box(ax, 7.0, 4.0, 2.6, 1.1, "Managed metrics\n(adaptive rubrics)", G1, fs=8)
box(ax, 7.0, 2.4, 2.6, 1.1, "Online monitors\n(sampled traces)", G1, fs=8)
box(ax, 7.0, 0.8, 2.6, 1.1, "Loss clusters,\noptimizer", G1, fs=8)
arrow(ax, 7.0, 4.5, 6.2, 3.8, LAV, ls="--", text="candidate judge", fs=7.5, off=(0.1, 0.25))
arrow(ax, 7.0, 2.9, 6.2, 2.4, SKY, ls="--")
save(fig, "ch30-fig01-harness")

# Fig 2: what to evaluate at each layer
rows = ["Intake", "Document extraction", "Screening", "Risk assessment", "NOC drafting", "Case closure", "The spine"]
cols = ["Set", "Primary metric", "Severe error", "Judge?"]
cells = [["52 notices", "accuracy, recall by type", "lock or password misrouted", "no"],
         ["documents (Ch22)", "field exact match", "wrong account number", "no"],
         ["hits (Ch12, Ch24)", "hit recall", "missed true match", "no"],
         ["K01-K12 (Ch12)", "decision agreement", "complete when refer", "no"],
         ["200 notes", "criteria pass rate", "unsupported claim, tone", "yes, J2"],
         ["evidence checks", "evidence completeness", "closed without evidence", "no"],
         ["48 letters (Ch27)", "duplicates, resumes", "two cases for one letter", "no"]]
fig, ax = plt.subplots(figsize=(9.6, 3.9)); ax.axis("off")
t = ax.table(cellText=cells, rowLabels=rows, colLabels=cols, loc="center", cellLoc="left")
t.auto_set_font_size(False); t.set_fontsize(8.2); t.scale(1, 1.55)
for (r, c), cell in t.get_celld().items():
    cell.set_edgecolor(G1)
    if r == 0: cell.set_facecolor("#E8EAF6")
    if r == 5 and c == 3: cell.set_facecolor("#EDE7F6")
save(fig, "ch30-fig02-layers")

# Fig 3: the test pyramid
fig, ax = canvas(8.6, 5.2, 10, 6)
levels = [("Production monitoring: sampled traces, judged, weekly", 2.2, CORAL), ("Flow tests: 48 letters through the spine", 3.6, SKY),
          ("Judged criteria: 200 notes, validated judge", 5.0, LAV), ("Component sets: 52 notices, 12 KYC, 104 guard items", 6.6, TEAL),
          ("Unit and code checks: hundreds, every commit", 8.4, IND)]
for i, (lab, w, c) in enumerate(levels):
    y = 4.9 - i * 1.0
    box(ax, 5 - w / 2, y, w, 0.8, lab, c, fs=8)
ax.text(9.7, 5.2, "fewer, slower,\ncostlier", ha="right", fontsize=8, color=CH); ax.text(9.7, 0.5, "many, fast,\nfree", ha="right", fontsize=8, color=CH)
save(fig, "ch30-fig04-pyramid")

# Fig 4: coverage
agents = ["Intake", "Extraction", "Screening", "Risk", "Drafting", "Closure"]
before = [1, 0, 0, 1, 0, 0]; after = [1, 1, 1, 1, 1, 1]
fig, ax = plt.subplots(figsize=(8.6, 3.2))
ax.barh(agents, after, color=G2, edgecolor=G1, label="labeled set, metric, threshold, owner (after)")
ax.barh(agents, before, color=TEAL, label="had a labeled set at the start of Part VI")
ax.set_xlim(0, 1.05); ax.set_xticks([]); ax.invert_yaxis(); ax.legend(fontsize=8, frameon=False, loc="lower right")
ax.set_title("Evaluation coverage by agent (illustrative): 2 of 6 to 6 of 6", fontsize=9.5, loc="left")
for s in ("top", "right", "bottom"): ax.spines[s].set_visible(False)
save(fig, "ch30-fig08-coverage")

# Fig 5: intake with intervals
from math import sqrt
def wil(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); r = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return (c - r) / d, (c + r) / d
fig, ax = plt.subplots(figsize=(8.6, 3.4))
items = [("rules baseline (executed 21 Nov)", 52, IND), ("gemini-3.5-flash, europe-west2, run 1 (10 Nov)", 47, LAV),
         ("gemini-3.5-flash, europe-west2, run 2 (10 Nov)", 47, LAV), ("gemini-3.1-flash-lite, global, run 1 (10 Nov)", 46, G1),
         ("gemini-3.1-flash-lite, global, run 2 (10 Nov)", 47, G1)]
for i, (lab, k, c) in enumerate(items):
    lo, hi = wil(k, 52); ax.plot([lo, hi], [i, i], color=c, lw=3); ax.scatter(k / 52, i, color=c, s=40, zorder=3)
    ax.text(0.705, i, f"{k}/52", va="center", fontsize=8.5)
ax.set_yticks(range(len(items))); ax.set_yticklabels([x[0] for x in items], fontsize=8.5); ax.invert_yaxis()
ax.set_xlim(0.7, 1.01); ax.set_xlabel("accuracy on 52 synthetic notices, with 95% Wilson interval")
ax.spines[["top", "right"]].set_visible(False)
save(fig, "ch30-fig03-intake")

# Fig 6: judge validation, kappa
fig, ax = plt.subplots(figsize=(8.6, 3.6))
js = ["J0", "J1", "J2"]; x = np.arange(3); w = 0.35
k1 = [V["dev_2.3.0"][j]["note_level"]["kappa"] for j in js]; k2 = [V["candidate_sample_2.4.0"][j]["note_level"]["kappa"] for j in js]
ax.bar(x - w / 2, k1, w, color=TEAL, label="dev set: 150 notes from the current prompt")
ax.bar(x + w / 2, k2, w, color=CORAL, label="candidate sample: 100 notes from the candidate")
hk = [V["dev_2.3.0"]["human_kappa_note"], V["candidate_sample_2.4.0"]["human_kappa_note"]]
ax.axhline(0.6, color=CH, ls="--", lw=1); ax.text(2.45, 0.61, "gate threshold 0.6", fontsize=8, ha="right")
for i in range(3):
    ax.text(i - w / 2, k1[i] + 0.02, f"{k1[i]:.2f}", ha="center", fontsize=8); ax.text(i + w / 2, k2[i] + 0.02, f"{k2[i]:.2f}", ha="center", fontsize=8)
ax.set_xticks(x); ax.set_xticklabels(["J0 shares the\ndrafting prompt", "J1 independent\nrubric", "J2 code checks +\nquoting rubric"])
ax.set_ylim(0, 1.05); ax.set_ylabel("Cohen's kappa vs adjudicated labels"); ax.legend(fontsize=8, frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
ax.set_title(f"Note-level agreement with humans (simulated). Reviewer vs reviewer: {hk[0]:.2f} and {hk[1]:.2f}", fontsize=9, loc="left")
save(fig, "ch30-fig05-judge-validation")

# Fig 7: the injection
I = D["injection"]
fig, ax = plt.subplots(figsize=(8.6, 3.2))
cats = ["J0: prompt-induced", "J0: other", "J2: prompt-induced", "J2: other"]
caught = [I["J0_caught_induced"], I["J0_caught"] - I["J0_caught_induced"], I["J2_caught_induced"], I["J2_caught"] - I["J2_caught_induced"]]
tot = [I["induced"], I["unsupported_true"] - I["induced"], I["induced"], I["unsupported_true"] - I["induced"]]
ax.barh(cats, tot, color=G2, edgecolor=G1); ax.barh(cats, caught, color=[CORAL, CORAL, TEAL, TEAL])
for i in range(4):
    ax.text(tot[i] + 0.4, i, f"{caught[i]} of {tot[i]} caught", va="center", fontsize=8.5)
ax.invert_yaxis(); ax.set_xlim(0, max(tot) + 8); ax.set_xlabel("unsupported claims in 200 notes from drafting-2.4.0 (simulated)")
ax.spines[["top", "right"]].set_visible(False)
save(fig, "ch30-fig06-injection")

# Fig 8: gate matrix
vers = ["drafting-2.3.0", "drafting-2.4.0", "drafting-2.4.1"]
rowsl = []; M = []
for vs, lab in (("dev_2.3.0", "validated on dev"), ("candidate_sample_2.4.0", "validated on candidate")):
    for j in js:
        rowsl.append(f"{j}, {lab}"); M.append([1 if {x['version']: x for x in G[vs][j]}[v]["decision"] == "PASS" else 0 for v in vers])
M = np.array(M)
fig, ax = plt.subplots(figsize=(8.6, 3.8))
ax.imshow(M, cmap=ListedColormap(["#F6C9BF", "#B2DFDB"]), aspect="auto")
for i in range(M.shape[0]):
    for j in range(3):
        ax.text(j, i, "PASS" if M[i, j] else "FAIL", ha="center", va="center", fontsize=8.5, color=CH, fontweight="bold" if (i == 0 and j == 1) else "normal")
ax.set_xticks(range(3)); ax.set_xticklabels([f"{v}\n(true fail {[x for x in G['dev_2.3.0']['J2'] if x['version']==v][0]['true_fail_rate_simulated']:.0%})" for v in vers], fontsize=8)
ax.set_yticks(range(len(rowsl))); ax.set_yticklabels(rowsl, fontsize=8.5)
ax.set_title("Gate decisions. Top left: the shared-prompt judge passes the regression", fontsize=9.5, loc="left")
save(fig, "ch30-fig09-gate")

# Fig 9: observed, corrected, true for 2.4.0 unsupported
fig, ax = plt.subplots(figsize=(8.6, 3.4))
lab = []; ob = []; co = []; tr = []
for vs, short in (("dev_2.3.0", "dev"), ("candidate_sample_2.4.0", "cand")):
    for j in js:
        g = {x["version"]: x for x in G[vs][j]}["drafting-2.4.0"]
        lab.append(f"{j} ({short})"); ob.append(g["observed_unsupported"]); co.append(g["corrected_unsupported"]); tr.append(g["true_unsupported_simulated"])
x = np.arange(len(lab)); w = 0.38
ax.bar(x - w / 2, ob, w, color=G1, label="observed by the judge"); ax.bar(x + w / 2, co, w, color=LAV, label="corrected for validated sensitivity and specificity")
ax.axhline(tr[0], color=CORAL, lw=1.6, ls="--"); ax.text(len(lab) - 0.5, tr[0] + 0.005, f"true rate (simulated) {tr[0]:.1%}", ha="right", fontsize=8, color=CORAL)
ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=8.5); ax.set_ylabel("unsupported-claim rate, drafting-2.4.0")
ax.legend(fontsize=8, frameon=False, loc="upper left"); ax.spines[["top", "right"]].set_visible(False)
save(fig, "ch30-fig07-correction")

# Fig 10: scoreboard
fig, ax = canvas(9.4, 4.8, 10, 5.6)
rows = [("EV-1", "Agents with a labeled set, metric, threshold, owner", "6 of 6 (illustrative; 2 of 6 before)", "met"),
        ("EV-2", "Judges validated on current and candidate outputs", "J2 only; J0 replaced", "met"),
        ("EV-3", "Severe errors on component sets at release", "0 on intake rules; drafting gated", "met"),
        ("EV-4", "Regressions passed by the gate", "1 with J0 (simulated); 0 with J2", "met"),
        ("EV-5", "Run-to-run agreement recorded for every model step", "intake 52/52 and 51/52 (measured)", "met"),
        ("EV-6", "Gate run in Cloud Build on every prompt change", "config written; not executed", "open")]
for i, (k, a, b, s) in enumerate(rows):
    y = 4.8 - i * 0.75; c = TEAL if s == "met" else CORAL
    ax.text(0.1, y, k, fontsize=9, fontweight="bold", color=CH); ax.text(0.9, y, a, fontsize=8.6, color=CH)
    ax.text(5.9, y, b, fontsize=8.2, color=CH); ax.text(9.5, y, s, fontsize=9, color=c, fontweight="bold")
save(fig, "ch30-fig10-scoreboard")
print("done")
