import json, sys, math
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
D = json.load(open("/workspace/book/lab/gcplab/runs/ch31_shadow.json"))
S = ["standard_retail", "joint", "sole_trader", "non_uk_documents", "pep_linked"]
SL = {"standard_retail": "Standard retail", "joint": "Joint", "sole_trader": "Sole trader", "non_uk_documents": "Non-UK documents", "pep_linked": "PEP-linked"}
COL = {"standard_retail": IND, "joint": TEAL, "sole_trader": LAV, "non_uk_documents": SKY, "pep_linked": CORAL}

# Fig 1: shadow infrastructure on GCP
fig, ax = canvas(9.8, 6.0, 10, 7)
zone(ax, 0.2, 3.9, 9.6, 2.9, "Production path (unchanged; humans decide)", TEAL)
box(ax, 0.5, 5.0, 1.8, 1.0, "Application\narrives", TEAL, fs=8)
box(ax, 2.8, 5.0, 2.0, 1.0, "Pub/Sub topic\nkyc-applications", G1, fs=8)
box(ax, 5.4, 5.0, 2.0, 1.0, "Case system\nqueue", TEAL, fs=8)
box(ax, 7.8, 5.0, 1.8, 1.0, "Reviewer\nroutes case", TEAL, fs=8, bold=True)
arrow(ax, 2.3, 5.5, 2.8, 5.5); arrow(ax, 4.8, 5.5, 5.4, 5.5); arrow(ax, 7.4, 5.5, 7.8, 5.5)
zone(ax, 0.2, 0.2, 9.6, 3.4, "Shadow path (separate project; read-only; no write tools)", LAV)
box(ax, 2.8, 2.2, 2.0, 1.0, "Shadow\nsubscription", G1, fs=8)
box(ax, 5.4, 2.2, 2.0, 1.0, "KYC agent kyc-1.x\nshadow service account", LAV, fs=8)
box(ax, 7.8, 2.2, 1.8, 1.0, "BigQuery\nshadow_routes", IND, fs=8)
box(ax, 5.4, 0.5, 2.0, 1.0, "Comparison view\n+ adjudication queue", CORAL, fs=8)
box(ax, 7.8, 0.5, 1.8, 1.0, "BigQuery\nhuman_routes", IND, fs=8)
arrow(ax, 3.8, 5.0, 3.8, 3.2, G1, text="fan-out", fs=7.5, off=(0.45, 0))
arrow(ax, 4.8, 2.7, 5.4, 2.7); arrow(ax, 7.4, 2.7, 7.8, 2.7)
arrow(ax, 8.7, 5.0, 8.7, 1.5, TEAL, ls="--", text="decision export", fs=7.5, off=(0.0, 0.0))
arrow(ax, 8.7, 2.2, 7.4, 1.2, IND, ls="--"); arrow(ax, 7.8, 1.0, 7.4, 1.0, IND, ls="--")
ax.text(0.5, 2.0, "Deny: case-system\nwrite permissions,\ncustomer messaging", fontsize=8, color=CORAL)
save(fig, "ch31-fig08-shadow-gcp")

# Fig 2: what shadow proves and what it does not
rows = [("Agent's route agrees with adjudicated truth, by stratum", "yes"), ("Severe error rate bounded, by stratum", "yes, if the stratum is large enough"),
        ("Agent is no worse than the first-line reviewer", "yes, against adjudication"), ("Behavior on real inputs, real volumes, month-end", "yes"),
        ("What happens when the agent's output is acted on", "no: nobody acts on it"), ("How reviewers behave when the agent has already decided", "no: automation bias is untested"),
        ("Rare strata (PEP-linked)", "no: too few cases"), ("Errors where agent and human agree", "only from a sample of agreements")]
fig, ax = plt.subplots(figsize=(9.6, 3.6)); ax.axis("off")
t = ax.table(cellText=[[a, b] for a, b in rows], colLabels=["Claim", "Does shadow mode show it?"], loc="center", cellLoc="left", colWidths=[0.62, 0.38])
t.auto_set_font_size(False); t.set_fontsize(8.4); t.scale(1, 1.5)
for (r, c), cell in t.get_celld().items():
    cell.set_edgecolor(G1)
    if r == 0: cell.set_facecolor("#E8EAF6")
    elif c == 1: cell.set_facecolor("#E0F2F1" if rows[r - 1][1].startswith("yes") else "#FBE9E7")
save(fig, "ch31-fig01-what-shadow-proves")

# Fig 3: weekly volumes by stratum
fig, ax = plt.subplots(figsize=(8.8, 3.6))
weeks = [str(w) for w in range(1, 7)]; bottom = np.zeros(6)
for s in S:
    v = np.array([D["weekly"][w][s]["n"] for w in weeks]); ax.bar(weeks, v, bottom=bottom, color=COL[s], label=SL[s]); bottom += v
ax.set_xlabel("shadow week"); ax.set_ylabel("applications (simulated)"); ax.legend(fontsize=8, ncol=5, loc="upper center", bbox_to_anchor=(0.5, 1.15), frameon=False)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch31-fig02-volumes")

# Fig 4: sample size: exact upper bound with zero and one severe error
n = np.arange(10, 1201, 5)
def up(k, n):
    lo, hi = k / n, 1.0
    for _ in range(50):
        m = (lo + hi) / 2; cdf = sum(math.comb(n, i) * m**i * (1 - m)**(n - i) for i in range(k + 1))
        lo, hi = (m, hi) if cdf > 0.05 else (lo, m)
    return hi
fig, ax = plt.subplots(figsize=(8.8, 3.8))
ax.plot(n, [up(0, x) * 100 for x in n], color=IND, label="0 severe errors observed")
ax.plot(n, [up(1, x) * 100 for x in n], color=CORAL, label="1 severe error observed")
ax.axhline(1, color=CH, ls="--", lw=1); ax.text(1190, 1.15, "exit-rule bound 1%", ha="right", fontsize=8)
for s, x in [("PEP-linked, 6 weeks", 19), ("Joint, 2 weeks", 120), ("Retail, 2 weeks", 519)]:
    ax.axvline(x, color=G1, lw=0.8); ax.text(x + 8, 9, s, fontsize=7.5, rotation=90, va="top")
ax.set_ylim(0, 10); ax.set_xlabel("cases in the stratum"); ax.set_ylabel("95% upper bound on severe rate (%)"); ax.legend(fontsize=8, frameon=False)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch31-fig03-sample-size")

# Fig 5: weekly agreement by stratum
fig, ax = plt.subplots(figsize=(8.8, 3.8))
for s in S[:4]:
    ax.plot(range(1, 7), [D["weekly"][str(w)][s]["agreement"] * 100 for w in range(1, 7)], marker="o", color=COL[s], label=SL[s])
ax.axvspan(2.5, 3.5, color=CORAL, alpha=0.12); ax.text(3, 97.3, "week 3:\nlicense format\nincident", ha="center", fontsize=7.5, color=CORAL)
ax.axvline(3.5, color=CH, ls=":", lw=1); ax.text(3.55, 99, "kyc-1.1", fontsize=7.5)
ax.set_ylim(78, 100); ax.set_xlabel("shadow week"); ax.set_ylabel("agent-human agreement (%)"); ax.legend(fontsize=8, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18))
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch31-fig05-agreement")

# Fig 6: adjudication outcomes by version
V = D["overall_by_version"]
fig, ax = plt.subplots(figsize=(8.2, 3.2))
for i, v in enumerate(["kyc-1.0", "kyc-1.1"]):
    a = V[v]["adjudication"]; hr, ar = a.get("human right", 0), a.get("agent right", 0)
    ax.barh(i, hr, color=TEAL, label="reviewer right" if i == 0 else None); ax.barh(i, ar, left=hr, color=LAV, label="agent right" if i == 0 else None)
    ax.text(hr / 2, i, str(hr), ha="center", va="center", color="white"); ax.text(hr + ar / 2, i, str(ar), ha="center", va="center", color="white")
ax.set_yticks([0, 1]); ax.set_yticklabels(["kyc-1.0 (weeks 1-3)", "kyc-1.1 (weeks 4-6)"]); ax.set_xlabel("disagreements adjudicated (simulated)")
ax.legend(fontsize=8, frameon=False, loc="lower right")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch31-fig04-adjudication")

# Fig 7: the exit rule, week by week
fig, ax = plt.subplots(figsize=(8.8, 3.4))
M = np.array([[1 if D["exit_by_week"][w]["strata"][s]["decision"] == "eligible" else 0 for w in range(6)] for s in S])
ax.imshow(M, cmap=matplotlib.colors.ListedColormap(["#FBE9E7", "#B2DFDB"]), aspect="auto")
for i, s in enumerate(S):
    for w in range(6):
        st = D["exit_by_week"][w]["strata"][s]
        ax.text(w, i, f"n={st['n']}\nUB {st['severe_upper_95']*100:.1f}%", ha="center", va="center", fontsize=7)
ax.set_yticks(range(5)); ax.set_yticklabels([SL[s] for s in S]); ax.set_xticks(range(6))
ax.set_xticklabels([f"wk {w+1}\n{D['exit_by_week'][w]['version']}" for w in range(6)], fontsize=8)
ax.set_title("Exit rule by stratum (green: eligible). n and upper bound on the current version only", fontsize=9, loc="left")
save(fig, "ch31-fig06-exit-rule")

# Fig 8: pooled versus stratified
I = D["injection"]
labels = ["Pooled, kyc-1.1,\nweeks 4-5", "Standard retail,\nkyc-1.1, weeks 4-5", "PEP-linked,\nall six weeks"]
vals = [I["pooled_current_version_week5"]["severe_upper_95"] * 100, D["exit_by_week"][4]["strata"]["standard_retail"]["severe_upper_95"] * 100, I["pep_linked_all_weeks"]["severe_upper_95"] * 100]
fig, ax = plt.subplots(figsize=(8.2, 3.6))
b = ax.bar(labels, vals, color=[G1, IND, CORAL])
for r, v, nn in zip(b, vals, [I["pooled_current_version_week5"]["n"], D["exit_by_week"][4]["strata"]["standard_retail"]["n"], I["pep_linked_all_weeks"]["n"]]):
    ax.text(r.get_x() + r.get_width() / 2, v + 0.4, f"{v:.1f}% (n={nn})", ha="center", fontsize=8)
ax.axhline(1, color=CH, ls="--", lw=1); ax.set_ylabel("95% upper bound on severe rate (%)")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch31-fig07-pooled")

# Fig 9: scoreboard
items = [("SH-1", "Exit rule written and signed before day one", "signed week 0", "met"),
         ("SH-2", "Strata with enough cases to decide", "1 of 5 (standard retail)", "met"),
         ("SH-3", "Severe errors caught in shadow before production", "28 in week 3 (incident) + 1 PEP", "met"),
         ("SH-4", "Exit rule fired", "week 5, standard retail only", "met"),
         ("SH-5", "Shared errors bounded (agreements sampled)", "0 of 123 sampled; bound 2.4%", "open"),
         ("SH-6", "Automation-bias check in limited production", "planned weeks 6-10", "open")]
fig, ax = canvas(10, 4.4, 10, 6.6)
for i, (k, d, r, st) in enumerate(items):
    y = 5.9 - i * 1.0
    ax.text(0.2, y, k, fontsize=9.5, fontweight="bold", color=CH); ax.text(1.0, y, d, fontsize=9, color=CH)
    ax.text(5.9, y, r, fontsize=8.5, color=CH); ax.text(9.4, y, st, fontsize=9.5, color=TEAL if st == "met" else CORAL, fontweight="bold")
save(fig, "ch31-fig09-scoreboard")
print("done")
