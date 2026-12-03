import json, sys
sys.path.insert(0, "/workspace/book/figsrc"); sys.path.insert(0, "/workspace/book/lab/gcplab")
from common import *
import numpy as np
from matplotlib.colors import ListedColormap
from gcplab.adoption import lab as L
plt.rcParams["text.parse_math"] = False
D = json.load(open("/workspace/book/lab/gcplab/runs/ch39_adoption.json"))
F = D["final"]; A = D["results"]["without_target"]; T = D["results"]["with_prompt_target"]
UN = ["complaints", "payments", "mortgage"]
LAB = {"complaints": "Complaints (6 teams)", "payments": "Payments exceptions (5 teams)", "mortgage": "Mortgage redemptions (4 teams)"}
COL = {"complaints": TEAL, "payments": IND, "mortgage": CORAL}
ROWS = {u: L.analyse(u, False)[1] for u in UN}

# Fig 1: what each measure measures, and where it comes from
fig, ax = canvas(11.5, 5.6, 11.5, 6.6)
levels = [("Access", "licenses assigned; eligible users", "Admin console; Gemini Enterprise licenses", G1),
          ("Activity", "logins, sessions, prompts, active users,\nfeature use, 'power users'", "Workspace Gemini reports; Gemini Enterprise\nsessions, turns and tool counts", G1),
          ("Task outcome", "minutes per case, turnaround,\nrework, errors caught", "systems of record: case, exception\nand redemption systems", TEAL),
          ("Business outcome", "cost per case, complaints upheld,\ncustomer outcomes, capacity released", "finance, complaints MI, Consumer Duty\noutcome monitoring", IND)]
for i, (k, what, src, c) in enumerate(levels):
    y = 0.5 + i * 1.45
    box(ax, 0.2, y, 2.4, 1.15, k, c, fs=10, bold=True, fill=0.25)
    box(ax, 2.8, y, 4.0, 1.15, what, c, fs=8.5)
    box(ax, 7.0, y, 4.3, 1.15, src, c, fs=8.5)
ax.text(2.8, 6.35, "What it counts", fontsize=9.5, fontweight="bold"); ax.text(7.0, 6.35, "Where it comes from", fontsize=9.5, fontweight="bold")
ax.text(0.2, 0.1, "Grey: what the platforms report. Teal and indigo: what the bank must measure itself, against a comparison.", fontsize=8, color=G1)
save(fig, "ch39-fig03-ladder")

# Fig 2: the stepped rollout
fig, ax = plt.subplots(figsize=(11, 4.6))
grid, labels = [], []
for u in UN:
    s = A[u]["schedule"]; h = A[u]["helper_schedule"]
    for t in sorted(s, key=lambda k: int(k)):
        row = []
        for w in range(D["weeks"]):
            v = 0
            if w >= s[t]: v = 1
            if h and w >= h[t]: v = 2
            row.append(v)
        grid.append(row); labels.append(f"{u} team {int(t) + 1}")
ax.imshow(np.array(grid), cmap=ListedColormap([G2, TEAL, IND]), aspect="auto", vmin=0, vmax=2)
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels, fontsize=7.5)
ax.set_xticks(range(D["weeks"])); ax.set_xticklabels([f"w{w}" for w in range(D["weeks"])], fontsize=8)
for y in (5.5, 10.5): ax.axhline(y, color="white", lw=3)
ax.axvline(D["target_week"] - 0.5, color=CORAL, ls=":", lw=1.5)
ax.set_title("Training waves randomized by team. Grey: not yet trained; teal: trained; indigo: redemption helper; dotted: prompt target (injection run)", fontsize=9)
save(fig, "ch39-fig02-rollout")

# Fig 3: the vanity dashboard
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
wk = range(D["weeks"])
for u in UN:
    a1.plot(wk, [x * 100 for x in A[u]["active_share_by_week"]], color=COL[u], lw=2, label=LAB[u])
    a2.plot(wk, A[u]["prompts_per_user_by_week"], color=COL[u], lw=2, label=LAB[u])
a1.set_title("Weekly active users, percent of licensed staff", fontsize=9.5); a1.set_ylim(0, 105); a1.set_xlabel("week")
a2.set_title("Prompts per licensed user per week", fontsize=9.5); a2.set_xlabel("week"); a2.legend(fontsize=8, frameon=False)
fig.suptitle("What the usage dashboard shows (simulated): every unit climbs; mortgage prompts are highest", fontsize=10)
save(fig, "ch39-fig01-dashboard")

# Fig 4: naive vs comparison
fig, ax = plt.subplots(figsize=(11, 4.4))
x = np.arange(3); w = 0.36
nb = [F["units"][u]["naive_before_after"] * 100 for u in UN]; fe = [F["units"][u]["fe_effect"] * 100 for u in UN]
ax.bar(x - w / 2, nb, w, color=G1, label="before and after (first two weeks against last two)")
ax.bar(x + w / 2, fe, w, color=TEAL, label="trained teams against not-yet-trained teams")
for i, u in enumerate(UN):
    ax.text(i + w / 2, fe[i] - 0.8, f"p = {F['units'][u]['fe_p']}", ha="center", fontsize=8.5, va="top")
    ax.text(i - w / 2, nb[i] - 0.8, f"{nb[i]:.1f}%", ha="center", fontsize=8.5, va="top")
ax.axhline(0, color=CH, lw=0.8); ax.set_ylim(-12, 2)
ax.set_xticks(x); ax.set_xticklabels([LAB[u] for u in UN], fontsize=9)
ax.set_ylabel("change in minutes per case, percent")
ax.legend(fontsize=8.5, frameon=False, loc="lower right")
ax.set_title("Two ways to measure the same quarter (simulated; effects illustrative)", fontsize=10)
save(fig, "ch39-fig04-comparison")

# Fig 5: the team that stopped using it
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
rows = ROWS["mortgage"]; s = A["mortgage"]["schedule"]; h = A["mortgage"]["helper_schedule"]
for t in sorted(s, key=int):
    rr = [r for r in rows if r["team"] == int(t)]
    a1.plot([r["week"] for r in rr], [r["sessions"] / r["people"] for r in rr], lw=1.8, label=f"team {int(t) + 1} (trained w{s[t]}, helper w{h[t]})")
    a2.plot([r["week"] for r in rr], [r["minutes"] for r in rr], lw=1.8)
a1.set_title("Mortgage servicing: sessions per person per week", fontsize=9.5); a1.set_xlabel("week"); a1.legend(fontsize=7.5, frameon=False)
a2.set_title("Minutes per redemption case (quarter-end spike in w11 and w12)", fontsize=9.5); a2.set_xlabel("week")
for a in (a1, a2):
    a.axvspan(8.5, 12.5, color=IND, alpha=0.06)
a1.text(9, a1.get_ylim()[1] * 0.92, "helper rollout", color=IND, fontsize=8)
save(fig, "ch39-fig07-stopped")

# Fig 6: guardrails
fig, ax = plt.subplots(figsize=(11, 4.2))
cats = [("complaints", "untrained", "rework_untrained"), ("complaints", "trained", "rework_trained"),
        ("payments", "untrained", "rework_untrained"), ("payments", "trained, before fix", "rework_trained"), ("payments", "after field check (w9)", "rework_after_fix"),
        ("mortgage", "untrained", "rework_untrained"), ("mortgage", "trained, generic assistant", "rework_trained"), ("mortgage", "redemption helper", "rework_helper")]
vals = [F["units"][u][k] * 100 for u, _, k in cats]
ax.bar(range(len(cats)), vals, color=[COL[u] if "untrained" not in lab else G1 for u, lab, _ in cats])
for i, v in enumerate(vals): ax.text(i, v + 0.05, f"{v:.2f}%", ha="center", fontsize=8.5)
ax.set_xticks(range(len(cats))); ax.set_xticklabels([f"{u}\n{lab}" for u, lab, _ in cats], fontsize=7.5)
ax.set_ylabel("cases reworked, percent"); ax.set_title("Guardrail: rework rate before and after (simulated; rates illustrative)", fontsize=10)
save(fig, "ch39-fig06-guardrails")

# Fig 7: the prompt target
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.4, 1]})
tot_a = [sum(A[u]["prompts_per_user_by_week"][w] * L.UNITS[u]["teams"] * L.UNITS[u]["people"] for u in UN) / sum(L.UNITS[u]["teams"] * L.UNITS[u]["people"] for u in UN) for w in wk]
tot_t = [sum(T[u]["prompts_per_user_by_week"][w] * L.UNITS[u]["teams"] * L.UNITS[u]["people"] for u in UN) / sum(L.UNITS[u]["teams"] * L.UNITS[u]["people"] for u in UN) for w in wk]
a1.plot(wk, tot_a, color=G1, lw=2, label="no target"); a1.plot(wk, tot_t, color=CORAL, lw=2, label="target of 30 prompts a week from w7")
a1.axvline(D["target_week"], color=CORAL, ls=":"); a1.legend(fontsize=8.5, frameon=False); a1.set_xlabel("week")
a1.set_title(f"Prompts per user per week, all units: +{F['dashboard_prompts_change_total'] * 100:.0f}% in the quarter", fontsize=9.5)
a2.bar([0, 1], [F["hours_saved_total_without"], F["hours_saved_total_with"]], color=[TEAL, CORAL])
for i, v in enumerate([F["hours_saved_total_without"], F["hours_saved_total_with"]]): a2.text(i, v + 15, f"{v:,.0f} h", ha="center", fontsize=9)
a2.set_xticks([0, 1]); a2.set_xticklabels(["no target", "prompt target"]); a2.set_ylim(0, 1200)
a2.set_title("Hours released in the quarter (estimated)", fontsize=9.5)
save(fig, "ch39-fig05-prompt-target")

# Fig 8: scoreboard
sc = [("AD-1", "Adoption measured by outcome in three business units", "minutes per case and rework from systems of record; stepped rollout", "met"),
      ("AD-2", "Effect estimated against a comparison, not before and after", "complaints -9.1% (p 0.055); payments -7.4% (p 0.04); mortgage generic -0.5% (p 0.65)", "met"),
      ("AD-3", "Guardrail breach found and fed back to engineering", "payments rework 2.54% to 2.00% after the week 9 field check", "met"),
      ("AD-4", "Prompt-count target recognized as vanity", "prompts +48%, hours released 1,018 to 1,005", "met"),
      ("AD-5", "The team that stopped using it diagnosed and served", "mortgage: helper rework 1.22%; effect -6.7% (p 0.33, design limit)", "partly met"),
      ("AD-6", "Live tenant data (Gemini reports, case systems)", "not run; all data simulated", "open"),
      ("AD-7", "Effect confirmed over a second quarter", "one simulated quarter only", "open")]
fig, ax = canvas(11.5, 4.2, 11.5, 4.6)
ax.text(0.1, 4.4, "Chapter 39 scoreboard (simulated)", fontsize=10)
for i, (k, m, r, st) in enumerate(sc):
    y = 3.75 - i * 0.55
    c = TEAL if st == "met" else (LAV if st == "partly met" else CORAL)
    ax.add_patch(FancyBboxPatch((0.1, y - 0.2), 0.12, 0.4, boxstyle="square,pad=0", fc=c, ec=c))
    ax.text(0.35, y, k, fontsize=8.5, va="center", fontweight="bold"); ax.text(1.05, y, m, fontsize=8, va="center")
    ax.text(5.2, y, r, fontsize=7.6, va="center"); ax.text(10.6, y, st, fontsize=8, va="center", color=c)
save(fig, "ch39-fig08-scoreboard")
print("ok")
