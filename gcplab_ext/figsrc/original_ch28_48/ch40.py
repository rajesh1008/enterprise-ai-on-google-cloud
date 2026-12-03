"""Chapter 40 figures and the exam-to-chapter mapping. No lab: the mapping below is the author's reading of the three
exam guides (read 21 November 2026) against the book's chapters. Levels: 2 = a chapter teaches it with a lab,
1 = a chapter touches it, 0 = not covered. Weights split each section's published weight equally across its
subsections (an assumption: the guides publish section weights only)."""
import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
plt.rcParams["text.parse_math"] = False

EXAMS = {
 "GAIL": {"name": "Generative AI Leader", "len": "90 min", "fee": 99, "valid": 3, "labs": False,
   "sections": [("Fundamentals of gen AI", 30), ("Google Cloud's gen AI offerings", 35),
                ("Techniques to improve model output", 20), ("Business strategies", 15)],
   "subs": [("1.1", "Core concepts and ML lifecycle", [2], 1), ("1.2", "Data types and quality", [21, 22, 23], 1),
            ("1.3", "Layers: infrastructure to applications", [2], 2), ("1.4", "Google's foundation models", [2, 33], 1),
            ("2.1", "Google Cloud's strengths", [2, 5], 1), ("2.2", "Gemini app, Gemini Enterprise, Workspace", [36, 37, 38], 2),
            ("2.3", "Customer experience offerings", [19], 1), ("2.4", "Building on Agent Platform; RAG", [2, 12, 19, 20], 2),
            ("2.5", "Agent tooling", [12, 24, 38], 2), ("3.1", "Model limitations and mitigations", [18, 20, 30, 43], 2),
            ("3.2", "Prompt engineering", [15], 1), ("3.3", "Grounding and sampling settings", [19, 20, 21], 2),
            ("4.1", "Implementation steps; measuring impact", [3, 39, 45], 2), ("4.2", "Secure AI, SAIF, IAM", [6, 7, 10, 11], 2),
            ("4.3", "Responsible AI and privacy", [8, 17, 35], 1)]},
 "PMLE": {"name": "Professional Machine Learning Engineer", "len": "2 h", "fee": 200, "valid": 2, "labs": False,
   "sections": [("Low-code AI solutions", 13), ("Managing data and models", 16), ("Scaling prototypes into models", 21),
                ("Serving and scaling", 20), ("ML pipelines", 18), ("Monitoring AI solutions", 13)],
   "subs": [("1.1", "BigQuery ML and AutoML", [], 0), ("1.2", "AI APIs and foundation models", [2, 22, 29, 33], 2),
            ("2.1", "Data preprocessing; PII", [8, 22], 1), ("2.2", "Prototyping in notebooks", [], 0),
            ("2.3", "Experiments; evaluation incl. LLM-as-a-judge", [30], 2), ("3.1", "Choosing model type and product", [4, 13], 1),
            ("3.2", "Training and fine-tuning", [], 0), ("3.3", "Training hardware", [], 0),
            ("4.1", "Serving, registry, rollout strategies", [16, 34], 1), ("4.2", "Scaling online serving", [29], 1),
            ("5.1", "End-to-end pipelines", [27, 34], 1), ("5.2", "Retraining policy; CI/CD/CT", [34, 43], 1),
            ("6.1", "Risks: exfiltration, malicious prompts, bias", [7, 10], 2), ("6.2", "Monitoring, drift, gen AI evaluation", [30, 32, 43], 2)]},
 "PAA": {"name": "Professional Agentic Architect", "len": "2 h + two labs", "fee": 200, "valid": 1, "labs": True,
   "sections": [("Low-code agents", 13), ("Coding agents", 17), ("Custom agents", 33), ("Evaluate and deploy", 22), ("Secure and govern", 15)],
   "subs": [("1.1", "Workflow Builder, CX Agent Studio", [38], 2), ("1.2", "Enterprise data into Gemini Enterprise", [19, 36], 2),
            ("2.1", "Coding agents with MCP, sandboxes", [24], 1), ("2.2", "Customizing coding agents", [], 0),
            ("3.1", "ADK agents, sessions, memory, model choice", [4, 12, 16, 17], 2), ("3.2", "RAG, Agent Identity, Registry, MCP", [6, 19, 21, 24], 2),
            ("3.3", "Orchestration: MCP, A2A, multiagent", [13, 25, 27], 2), ("4.1", "Evaluation: golden sets, continuous", [30, 31], 2),
            ("4.2", "Runtime choice, troubleshooting, cost", [16, 29, 32, 33], 2), ("5.1", "Auth, Agent Gateway, Model Armor", [6, 9, 10, 26], 2),
            ("5.2", "Guardrails, HITL, identity propagation", [10, 18, 25], 2)]},
}
# What Halcyon needed that no guide names (term searches over the three guides, 21 November 2026)
OMIT = [("Perimeter (VPC Service Controls)", [7]), ("Residency, CMEK, retention", [8]), ("Audit evidence for a regulator", [11, 44]),
        ("What should not be an agent", [13]), ("Shadow mode and the exit rule", [31]), ("Model risk and validation", [35]),
        ("Exit: portability, model retirement", [5, 43]), ("Release gates in Terraform and Cloud Build", [34]),
        ("Systems that cannot change", [28]), ("Operating: on-call, vendor change", [43])]
GUIDE_HITS = {"VPC Service Controls": (0, 0, 0), "CMEK or residency": (0, 0, 0), "audit": (0, 0, 0), "model risk": (0, 0, 0),
              "regulat-": (0, 0, 0), "portab-, migrat-, retire": (0, 0, 0), "shadow": (0, 0, 0), "Terraform": (0, 0, 0),
              "cost": (3, 2, 4), "Model Armor": (0, 1, 3), "human in the loop": (2, 0, 2)}

def coverage(ex):
    e = EXAMS[ex]; out = {0: 0.0, 1: 0.0, 2: 0.0}
    secs = {str(i + 1): w for i, (_, w) in enumerate(e["sections"])}
    n = {}
    for sid, *_ in e["subs"]: n[sid[0]] = n.get(sid[0], 0) + 1
    for sid, _, ch, lv in e["subs"]:
        out[lv] += secs[sid[0]] / n[sid[0]]
    return {k: round(v, 1) for k, v in out.items()}

COV = {ex: coverage(ex) for ex in EXAMS}
if __name__ == "__main__":
    json.dump({"coverage": COV, "exams": EXAMS, "omit": OMIT}, open("/workspace/book/figsrc/ch40_mapping.json", "w"), indent=1)
    print(COV)

    # Fig 1: the three exams at a glance
    fig, ax = plt.subplots(figsize=(11, 3.8))
    cols = [IND, TEAL, CORAL, LAV, SKY, G1]
    for r, ex in enumerate(["GAIL", "PMLE", "PAA"]):
        left = 0
        for i, (s, w) in enumerate(EXAMS[ex]["sections"]):
            ax.barh(r, w, left=left, color=cols[i], alpha=0.8, edgecolor="white")
            import textwrap; ax.text(left + w / 2, r, textwrap.fill(s, max(8, int(w * 0.95))) + f"\n{w}%", ha="center", va="center", fontsize=7, color="white" if i < 3 else CH)
            left += w
    ax.set_yticks(range(3)); ax.set_yticklabels([f"{EXAMS[e]['name']}\n{EXAMS[e]['len']}, ${EXAMS[e]['fee']}, valid {EXAMS[e]['valid']} yr" for e in ["GAIL", "PMLE", "PAA"]], fontsize=8.5)
    ax.invert_yaxis(); ax.set_xlim(0, 100); ax.set_xlabel("approximate share of the exam (published section weights)")
    ax.set_title("Three Google Cloud exams that touch enterprise AI, as published on 21 November 2026", fontsize=10)
    save(fig, "ch40-fig01-exams")

    # Fig 2: mapping heatmap, subsections x book parts
    parts = [("I Estate", 1, 5), ("II Identity, perimeter", 6, 11), ("III ADK, Runtime", 12, 18), ("IV Retrieval", 19, 23),
             ("V A2A, MCP, gateway", 24, 29), ("VI Eval, cost, risk", 30, 35), ("VII Gemini Ent., Workspace", 36, 40), ("VIII Production", 41, 48)]
    rows, labels = [], []
    for ex in ["GAIL", "PMLE", "PAA"]:
        for sid, t, ch, lv in EXAMS[ex]["subs"]:
            rows.append([max([lv for c in ch if a <= c <= b] or [0]) for _, a, b in parts]); labels.append(f"{ex} {sid} {t}")
    fig, ax = plt.subplots(figsize=(11, 12))
    from matplotlib.colors import ListedColormap
    ax.imshow(np.array(rows), cmap=ListedColormap([G2, SKY, TEAL]), aspect="auto", vmin=0, vmax=2)
    ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels, fontsize=7.5)
    ax.set_xticks(range(len(parts))); ax.set_xticklabels([p[0] for p in parts], fontsize=8, rotation=20, ha="right")
    for y in (14.5, 28.5): ax.axhline(y, color="white", lw=4)
    ax.set_title("Exam subsections mapped to the book's parts. Teal: taught with a lab; blue: touched; grey: not covered", fontsize=9.5)
    fig.tight_layout(); fig.subplots_adjust(left=0.33); fig.savefig("/workspace/book/figures/ch40-fig03-mapping.png", dpi=180); plt.close(fig)

    # Fig 3: postings vs guides
    skills = ["ADK agents, tools, callbacks", "Sessions and Memory Bank", "MCP and A2A", "Agent identity and IAM", "Model Armor, guardrails",
              "VPC Service Controls perimeter", "Evaluation: gold sets, judges", "Model risk (e.g., SR 11-7)", "Cost per case / consumption",
              "Terraform, CI/CD", "Regulated delivery", "Defending decisions", "Certification asked for"]
    # 2 = named, 1 = nice to have or preferred, 0 = not named
    M = {"J-01 ADK Architect (bank program)": [2, 2, 1, 2, 0, 2, 2, 2, 2, 2, 2, 2, 1],
         "J-06 Forward Deployed Architect": [2, 2, 2, 2, 2, 2, 2, 0, 2, 2, 2, 2, 1],
         "J-07 Forward Deployed Engineer": [2, 1, 2, 2, 2, 0, 2, 0, 1, 2, 0, 0, 1],
         "PAA guide": [2, 2, 2, 2, 2, 0, 2, 0, 2, 0, 0, 0, 0], "PMLE guide": [0, 0, 0, 0, 2, 0, 2, 0, 2, 2, 0, 0, 0],
         "GAIL guide": [0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0, 0]}
    fig, ax = plt.subplots(figsize=(11, 5.6))
    A = np.array(list(M.values())).T
    ax.imshow(A, cmap=ListedColormap([G2, LAV, IND]), aspect="auto", vmin=0, vmax=2)
    ax.set_yticks(range(len(skills))); ax.set_yticklabels(skills, fontsize=8)
    ax.set_xticks(range(len(M))); ax.set_xticklabels(list(M), fontsize=7.5, rotation=15, ha="right")
    ax.axvline(2.5, color="white", lw=4)
    ax.set_title("What three postings (read 21 November 2026) and the three exam guides name\nIndigo: named; lavender: preferred or partial; grey: not named", fontsize=9)
    save(fig, "ch40-fig02-postings")

    # Fig 4: omissions
    fig, ax = canvas(11, 5.2, 11, 6.0)
    ax.text(0.2, 5.7, "What Halcyon needed that none of the three exam guides names", fontsize=10, fontweight="bold")
    for i, (t, ch) in enumerate(OMIT):
        x = 0.2 + (i % 2) * 5.5; y = 4.8 - (i // 2) * 1.0
        box(ax, x, y, 3.6, 0.75, t, CORAL, fs=8.5, fill=0.15)
        box(ax, x + 3.8, y, 1.4, 0.75, "Ch " + ", ".join(map(str, ch)), IND, fs=8.5, fill=0.1)
    ax.text(0.2, 0.05, "Term searches over the guides found no mention of VPC Service Controls, CMEK, residency, audit, model risk, regulation, portability, shadow or Terraform.", fontsize=7.8, color=CH)
    save(fig, "ch40-fig04-omissions")

    # Fig 5: study plan
    fig, ax = plt.subplots(figsize=(11, 4.2))
    plan = [("Weeks 1-2: estate and identity (Ch 1-2, 6-7)", 0, 2, IND), ("Weeks 3-5: ADK, Runtime, memory (Ch 12, 16-17)", 2, 3, TEAL),
            ("Weeks 6-7: retrieval and grounding (Ch 19-21)", 5, 2, SKY), ("Weeks 8-9: MCP, A2A, gateway; low-code (Ch 24-26, 38)", 7, 2, LAV),
            ("Weeks 10-11: evaluation, observability, cost (Ch 30, 32-33)", 9, 2, CORAL), ("Week 12: coding agents (not in this book); sample questions", 11, 1, G1),
            ("Throughout: omissions (Ch 5, 8, 11, 13, 31, 35)", 0, 12, CH)]
    for i, (t, s, d, c) in enumerate(plan):
        ax.barh(i, d, left=s, color=c, alpha=0.75)
    ax.set_yticks(range(len(plan))); ax.set_yticklabels([p[0] for p in plan], fontsize=8); ax.invert_yaxis(); ax.set_xlim(0, 12); ax.set_xticks(range(13)); ax.set_xlabel("week")
    ax.set_title("A twelve-week plan for the agentic exam, built on the book's labs (illustrative pacing)", fontsize=10)
    save(fig, "ch40-fig05-study-plan")

    # Fig 6: evidence ladder
    fig, ax = canvas(11, 4.6, 11, 5.0)
    steps = [("Badge", "passed a multiple-choice\nexam on a topic list", G1), ("Badge with labs", "executed set tasks in a\nprovided environment", SKY),
             ("Artifact", "a repository, an ADR,\na run record someone\ncan rerun", TEAL), ("Defended decision", "explains a trade-off\nunder questioning, including\nwhat they would not build", IND)]
    for i, (k, d, c) in enumerate(steps):
        x = 0.3 + i * 2.7; y = 0.6 + i * 0.9
        box(ax, x, y, 2.4, 1.2, f"{k}\n\n{d}", c, fs=8, fill=0.2)
        if i: arrow(ax, x - 0.3 + 0.0, y + 0.2, x, y + 0.4)
    ax.text(0.3, 4.6, "Evidence of ability, from weakest to strongest", fontsize=10, fontweight="bold")
    save(fig, "ch40-fig06-evidence")
    print("ok")
