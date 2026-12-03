"""Chapter 47 figures. No lab: the loop design (competencies, formats, coverage, times, anchors) is the author's,
held here as data so a reader can change it and recompute. Halcyon is synthetic."""
import json, sys, textwrap
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np

COMP = [("C1", "Boundary and identity"), ("C2", "Flow decomposition"), ("C3", "Building agents (ADK)"),
        ("C4", "Evaluation and evidence"), ("C5", "Operations and cost"), ("C6", "Explaining to risk and audit"),
        ("C7", "Judgment: deciding against")]
# format: name, candidate minutes, interviewers, minutes per interviewer (incl. reading and independent scoring)
FMT = [("F1", "Take-home, AI tools allowed", 120 + 45, 1, 30 + 45 + 15),
       ("F2", "Timed ADK exercise", 75, 1, 75 + 15),
       ("F3", "Perimeter scenario", 60, 2, 60 + 15),
       ("F4", "Flow design whiteboard", 75, 2, 75 + 15),
       ("F5", "Present a past system", 60, 3, 60 + 15)]
# 2 = primary (scored with anchors), 1 = secondary (noted, may move a score by one)
COV = {"F1": {"C3": 2, "C4": 2, "C7": 1},
       "F2": {"C3": 2, "C1": 1, "C5": 1},
       "F3": {"C1": 2, "C6": 1, "C7": 1},
       "F4": {"C2": 2, "C5": 2, "C4": 1},
       "F5": {"C7": 2, "C6": 2, "C4": 1, "C2": 1}}

def summary():
    cand = sum(f[2] for f in FMT); intv = sum(f[3] * f[4] for f in FMT)
    per = {c: [f for f in COV if c in COV[f]] for c, _ in COMP}
    prim = {c: [f for f in COV if COV[f].get(c) == 2] for c, _ in COMP}
    return {"candidate_minutes": cand, "interviewer_minutes": intv, "interviewers": sum(f[3] for f in FMT),
            "formats_per_competency": {c: len(v) for c, v in per.items()},
            "primary_per_competency": {c: len(v) for c, v in prim.items()},
            "competencies_per_format": {f: len(v) for f, v in COV.items()},
            "max_competencies_scored_in_one_format": max(len(v) for v in COV.values())}

if __name__ == "__main__":
    S = summary(); json.dump(S, open("/workspace/book/figsrc/ch47_loop.json", "w"), indent=1); print(json.dumps(S))

    # Fig 1: coverage matrix
    M = np.array([[COV[f[0]].get(c, 0) for f in FMT] for c, _ in COMP])
    fig, ax = plt.subplots(figsize=(10, 4.6))
    from matplotlib.colors import ListedColormap
    ax.imshow(M, cmap=ListedColormap(["white", "#B2DFDB", TEAL]), vmin=0, vmax=2, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, {0: "", 1: "noted", 2: "scored"}[M[i, j]], ha="center", va="center", fontsize=9,
                    color="white" if M[i, j] == 2 else CH)
    ax.set_xticks(range(5)); ax.set_xticklabels([textwrap.fill(f"{f[0]} {f[1]}", 16) for f in FMT], fontsize=8.5)
    ax.set_yticks(range(7)); ax.set_yticklabels([f"{c} {n}" for c, n in COMP], fontsize=9)
    ax.set_xticks(np.arange(-.5, 5), minor=True); ax.set_yticks(np.arange(-.5, 7), minor=True)
    ax.grid(which="minor", color=G1, lw=0.8); ax.tick_params(which="minor", length=0)
    ax.set_title("Seven competencies, five formats: each competency is scored in at least one round and seen in at least two", fontsize=10)
    save(fig, "ch47-fig01-coverage")

    # Fig 2: time per format
    fig, ax = plt.subplots(figsize=(10, 3.8)); x = np.arange(5)
    ax.bar(x - 0.2, [f[2] for f in FMT], 0.4, color=IND, label="candidate minutes")
    ax.bar(x + 0.2, [f[3] * f[4] for f in FMT], 0.4, color=CORAL, label="interviewer minutes (all interviewers)")
    for i, f in enumerate(FMT):
        ax.text(i - 0.2, f[2] + 4, str(f[2]), ha="center", fontsize=8.5); ax.text(i + 0.2, f[3] * f[4] + 4, str(f[3] * f[4]), ha="center", fontsize=8.5)
    ax.set_xticks(x); ax.set_xticklabels([textwrap.fill(f[1], 16) for f in FMT], fontsize=8.5); ax.set_ylabel("minutes")
    ax.legend(frameon=False, fontsize=8.5); [ax.spines[s].set_visible(False) for s in ("top", "right")]
    ax.set_title(f"What the loop costs: {S['candidate_minutes']} candidate minutes and {S['interviewer_minutes']} interviewer minutes, including independent scoring", fontsize=10)
    save(fig, "ch47-fig02-time")

    # Fig 3: the boundary whiteboard, a strong answer
    fig, ax = canvas(12, 6.6, 12, 6.8)
    ax.text(0.1, 6.55, "The boundary whiteboard: what a strong answer draws in ten minutes (UK customer data, one agent that drafts letters)", fontsize=10, fontweight="bold")
    zone(ax, 0.3, 0.5, 8.2, 5.6, "Service perimeter (VPC Service Controls)", IND)
    zone(ax, 0.6, 0.8, 3.7, 4.8, "Agent project (europe-west2)", TEAL, ls=":")
    box(ax, 0.9, 4.2, 3.1, 0.8, "Agent runtime\nown service account", TEAL)
    box(ax, 0.9, 2.9, 3.1, 0.8, "Sessions and memory\nregion, retention", TEAL)
    box(ax, 0.9, 1.1, 3.1, 1.2, "Audit logs, Data Access on\nsink inside, no exclusions", TEAL)
    zone(ax, 4.6, 0.8, 3.6, 4.8, "Platform project", LAV, ls=":")
    box(ax, 4.9, 4.2, 3.0, 0.8, "Gateway and ledger\nevery model and tool call", LAV)
    box(ax, 4.9, 2.9, 3.0, 0.8, "Retrieval index\npermission and status filter", LAV)
    box(ax, 4.9, 1.1, 3.0, 1.2, "Keys (CMEK), prompts\nand pins, versioned", LAV)
    box(ax, 9.0, 4.2, 2.7, 0.8, "Model endpoint\nregional, pinned", CORAL)
    box(ax, 9.0, 2.6, 2.7, 1.0, "Letter sent by a person\nor a rule, never the agent", CORAL)
    box(ax, 9.0, 1.0, 2.7, 1.0, "What leaves: named,\nlogged, approved", CORAL)
    arrow(ax, 4.0, 4.6, 4.9, 4.6); arrow(ax, 7.9, 4.6, 9.0, 4.6, text="ingress rule", off=(0, 0.15))
    arrow(ax, 4.0, 3.3, 4.9, 3.3); arrow(ax, 7.9, 3.1, 9.0, 3.1, ls="--", text="proposal only", off=(0, 0.15))
    save(fig, "ch47-fig03-boundary")

    # Fig 4: anchored scale for C7
    anchors = [(1, "Names a product choice;\nno alternative, no cost"),
               (2, "Names an alternative\nconsidered; cost vague"),
               (3, "Names what was rejected,\nwhy, and what it cost"),
               (4, "As 3, plus what evidence\nwould reverse it, and who\nwas persuaded and how")]
    fig, ax = canvas(11, 3.3, 11, 3.4)
    ax.text(0.1, 3.15, "A behaviorally anchored scale for C7 (judgment: deciding against). The interviewer scores the evidence heard, not the impression", fontsize=9.6, fontweight="bold")
    for i, (s, t) in enumerate(anchors):
        box(ax, 0.2 + i * 2.7, 0.5, 2.5, 2.1, f"{s}\n\n{t}", [G1, SKY, TEAL, IND][i], fs=9)
    save(fig, "ch47-fig04-anchors")

    # Fig 5: the loop timeline
    fig, ax = canvas(12, 4.2, 12, 4.4)
    ax.text(0.1, 4.2, "The loop over one week: the take-home is followed up in person, and each score is written before anyone discusses it", fontsize=10, fontweight="bold")
    steps = [(0.2, "Day 0\nbrief sent:\ntake-home, AI\ntools allowed", G1), (2.0, "Day 3\nsubmission\n(two hours'\nwork, capped)", SKY),
             (3.8, "Day 5 a.m.\nF1 follow-up\nF2 ADK exercise", TEAL), (5.6, "Day 5 p.m.\nF3 perimeter\nF4 flow design", TEAL),
             (7.4, "Day 6\nF5 past system\n(model risk\non the panel)", TEAL), (9.2, "Day 6 p.m.\ndebrief: scores\nwritten after\neach round are\nread first", CORAL)]
    for x, t, c in steps: box(ax, x, 1.2, 1.6, 2.3, t, c, fs=8.6)
    for i in range(5): arrow(ax, steps[i][0] + 1.6, 2.35, steps[i + 1][0], 2.35)
    ax.text(6, 0.55, "Candidate questions are answered at every round; the candidate receives written feedback either way", ha="center", fontsize=9)
    save(fig, "ch47-fig05-week")

    # Fig 6: red flags both directions
    fig, ax = canvas(12, 5.4, 12, 5.6)
    ax.text(0.1, 5.4, "Red flags in both directions: each one on the left has a mirror on the right", fontsize=10, fontweight="bold")
    L = ["Lists products, cannot say why", "Cannot name a decision they lost", "Draws the agent sending the letter",
         "Evaluation means 'we tested it'", "AI tool output defended, not understood"]
    Rr = ["Loop tests product trivia", "No one can name a decision the team reversed", "No risk or security voice on the panel",
          "No scoring anchors; debrief decides", "AI tools banned in the take-home, used daily at work"]
    ax.text(2.9, 4.85, "In the candidate", ha="center", fontweight="bold"); ax.text(9.1, 4.85, "In the employer", ha="center", fontweight="bold")
    for i, (a, b) in enumerate(zip(L, Rr)):
        y = 3.95 - i * 0.85; box(ax, 0.4, y, 5.0, 0.65, a, CORAL, fs=9); box(ax, 6.6, y, 5.0, 0.65, b, IND, fs=9)
        ax.plot([5.4, 6.6], [y + 0.32, y + 0.32], color=G1, lw=1, ls=":")
    save(fig, "ch47-fig06-red-flags")
    print("ok")
