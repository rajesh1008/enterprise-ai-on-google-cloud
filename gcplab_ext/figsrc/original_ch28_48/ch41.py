"""Chapter 41 figures, drawn from runs/ch41_flow.json (Halcyon is synthetic)."""
import json, sys, textwrap
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
from matplotlib.colors import ListedColormap
plt.rcParams["text.parse_math"] = False
R = json.load(open("/workspace/book/lab/gcplab/runs/ch41_flow.json"))
F = R["design_final"]["components"]
CLS = {"CODE": IND, "RULE": SKY, "SMALL_MODEL": LAV, "GEMINI_CALL": LAV, "AGENT": CORAL, "HUMAN": TEAL}

# Fig 1: seven agents, what became of each
fig, ax = canvas(11.5, 5.6, 11.5, 6.4)
ax.text(0.1, 6.15, "The seven agents of Chapter 1 and what each became in the final design", fontsize=10.5, fontweight="bold")
seven = [("1 Intake", "S01 claim (code)\nS02 classifier (model)", True), ("2 Document extraction", "S03 reader, S03D document reader (model)\nS04 rules D1-D5", True),
         ("3 Screening", "S05 sanctions query (code)\nS06 adverse-media triage (agent)\nS07 disposition (rule)", True),
         ("4 Risk assessment", "S08 score, S10 rating (rules)\nS09 summary (code)", False),
         ("5 Notice drafting", "S11 retrieval (code)\nS12 drafter, supervisor (model)", True),
         ("6 Customer communication", "S13 template (rule)\nS14 send after approval (code)", False),
         ("7 Case closure", "S15 close and evidence (code)", False)]
for i, (a, b, kept) in enumerate(seven):
    y = 5.3 - i * 0.78
    box(ax, 0.2, y, 2.9, 0.62, a, LAV if kept else G1, fs=9, fill=0.2 if kept else 0.1, bold=True)
    arrow(ax, 3.15, y + 0.31, 3.9, y + 0.31)
    box(ax, 4.0, y, 5.0, 0.62, b, IND if not kept else LAV, fs=8, fill=0.08)
    ax.text(9.2, y + 0.31, "survived as a model step" if kept else "cut: no model", fontsize=8.5, va="center", color=LAV if kept else CH, fontweight="bold")
save(fig, "ch41-fig02-seven-to-four")

# Fig 2: business flow, two entry paths into one spine
fig, ax = canvas(12, 4.6, 12, 5.0)
ax.text(0.1, 4.75, "Two kinds of case, one spine (Workflows, europe-west2)", fontsize=10.5, fontweight="bold")
box(ax, 0.2, 3.3, 2.2, 0.8, "KYC refresh due\n(scheduler or event)", SKY, fs=8)
box(ax, 0.2, 1.7, 2.2, 0.8, "Notice-of-correction\nletter arrives (Pub/Sub)", SKY, fs=8)
stages = ["Claim\nS01", "Classify\nS02", "Read\nS03, S03D, S04", "Screen\nS05-S07", "Assess\nS08-S10", "Draft\nS11, S12, SUP", "Review\nperson", "Write\nS13, S14", "Close\nS15"]
for i, s in enumerate(stages):
    x = 2.9 + i * 1.0
    box(ax, x, 2.45, 0.92, 1.0, s, CORAL if "person" in s else (LAV if i in (1, 2, 5) else (CORAL if i == 3 else IND)), fs=7.3)
    if i: arrow(ax, x - 0.08, 2.95, x, 2.95)
arrow(ax, 2.4, 3.7, 2.9, 3.1); arrow(ax, 2.4, 2.1, 2.9, 2.8)
ax.text(2.9, 1.9, "A rule after S02 decides which stages a notice case needs (illustrative); the lab runs one KYC refresh case", fontsize=8, color=CH)
ax.text(2.9, 1.5, "Indigo: deterministic. Lavender: a model call. Coral outline: contains the agent (S06). Pink: a named person decides.", fontsize=8, color=CH)
zone(ax, 2.75, 1.3, 9.2, 2.45, "", TEAL)
save(fig, "ch41-fig01-business-flow")

# Fig 3: components by class
fig, ax = plt.subplots(figsize=(11.5, 3.8))
for i, c in enumerate(F):
    ax.bar(i, 1, color=CLS[c["class"]], edgecolor="white")
    ax.text(i, 0.5, c["id"], rotation=90, ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
ax.set_xticks([]); ax.set_yticks([]); ax.set_xlim(-0.6, len(F) - 0.4)
for k, (lab, col) in enumerate([("code", IND), ("rule", SKY), ("single model call", LAV), ("agent", CORAL), ("person", TEAL)]):
    ax.bar(0, 0, color=col, label=lab)
ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.02), frameon=False, fontsize=8.5)
ax.set_title("The final flow's eighteen components by class: eleven deterministic, six model steps (one an agent), one person", fontsize=10)
save(fig, "ch41-fig03-classes")

# Fig 4: identity end to end
fig, ax = canvas(12, 5.6, 12, 6.2)
ax.text(0.1, 5.95, "Identity end to end: who acts at each step, and through which door", fontsize=10.5, fontweight="bold")
pr = {}
for c in F: pr.setdefault(c["principal"], []).append(c["id"])
for i, (p, ids) in enumerate(pr.items()):
    y = 5.2 - i * 0.48
    col = CORAL if p.startswith("ag-") else (TEAL if p.startswith("user") else IND)
    box(ax, 0.2, y, 2.3, 0.38, p, col, fs=8, fill=0.15)
    ax.text(2.7, y + 0.19, ", ".join(ids), fontsize=8, va="center")
ax.text(6.3, 5.2, "Agent principals (coral): Agent Identity on Agent Runtime;\nmodel calls only through the gateway, on a route generated\nfrom the design's records.", fontsize=8.5, va="top")
ax.text(6.3, 4.0, "Service principals (indigo): one service account per\nservice, no keys (organization policy), tools through\nMCP servers with one scope per tool.", fontsize=8.5, va="top")
ax.text(6.3, 2.8, "People (teal): the reviewer's own identity; the decision\nis recorded with the reviewer's id, and the send tool\nrequires that decision.", fontsize=8.5, va="top")
ax.text(6.3, 1.6, "The bank's systems receive the case-scoped identity in the\nform each can use (Chapter 28).", fontsize=8.5, va="top")
save(fig, "ch41-fig04-identity")

# Fig 5: perimeter and residency
fig, ax = canvas(12, 5.4, 12, 6.0)
ax.text(0.1, 5.75, "The perimeter and where data lives: everything in europe-west2, inside one VPC Service Controls perimeter", fontsize=10, fontweight="bold")
zone(ax, 0.2, 0.5, 8.0, 4.9, "Perimeter (production projects)", TEAL)
for i, s in enumerate(R["design_final"]["stores"]):
    box(ax, 0.5 + (i % 2) * 3.9, 4.25 - (i // 2) * 0.95, 3.6, 0.7, f"{s['name']}\n{s['service']}, CMEK", IND, fs=7.6)
box(ax, 0.5, 0.75, 3.6, 0.6, "Gateway, Workflows, Cloud Run,\nAgent Runtime (six model steps)", LAV, fs=7.6)
box(ax, 8.9, 3.9, 2.9, 0.9, "Gemini 3.5 Flash\neurope-west2 endpoint\n(Google, relied on)", SKY, fs=8)
box(ax, 8.9, 2.4, 2.9, 0.9, "Screening provider,\nmedia search, print\nservice (egress rules)", G1, fs=8)
box(ax, 8.9, 0.9, 2.9, 0.9, "Global endpoint and\neu multi-region:\nnot used", CORAL, fs=8, ls="--")
arrow(ax, 8.2, 4.3, 8.9, 4.3); arrow(ax, 8.2, 2.85, 8.9, 2.85)
save(fig, "ch41-fig05-perimeter")

# Fig 6: doors used by the case (MCP, gateway, A2A/agent runtime, internal)
hops = R["case_final"]["hops"]
doors = {"gateway (model calls)": sum("gateway" in h["door"] for h in hops), "MCP servers (tools)": sum("mcp" in h["door"] for h in hops),
         "internal rules and code": sum(h["door"] == "internal" for h in hops), "retrieval": sum("vector" in h["door"] for h in hops),
         "review queue": sum("review" in h["door"] for h in hops)}
fig, ax = plt.subplots(figsize=(9, 3.4))
ax.barh(list(doors), list(doors.values()), color=[LAV, IND, SKY, G1, TEAL])
for i, v in enumerate(doors.values()): ax.text(v + 0.1, i, str(v), va="center", fontsize=9)
ax.invert_yaxis(); ax.set_xlabel("hops in the synthetic case (some hops use two doors)")
ax.set_title("The doors one case passed through (lab, 21 November 2026; simulated outputs)", fontsize=10)
save(fig, "ch41-fig06-doors")

# Fig 7: the ladder per model step
models = [c for c in F if c.get("ladder")]
SHORT = {"S02": "S02 classifier", "S03": "S03 letter reader", "S03D": "S03D document reader", "S06": "S06 adverse-media triage (agent)", "S12": "S12 drafter", "SUP": "SUP supervisor"}
rungs = ["R0 full", "R1 less thinking", "R2 rules/templates", "R3 person", "R4 off"]
M = []
for c in models:
    l = c["ladder"]
    row = [2, 2 if "R1" in l else 0, 2 if "R2" in l else 0, 2, 1]
    M.append(row)
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.imshow(np.array(M), cmap=ListedColormap([G2, SKY, TEAL]), vmin=0, vmax=2, aspect="auto")
ax.set_yticks(range(len(models))); ax.set_yticklabels([SHORT[c["id"]] for c in models], fontsize=8)
ax.set_xticks(range(5)); ax.set_xticklabels(rungs, fontsize=8)
ax.set_title("The ladder for each model step (Chapter 29). Teal: a rung the step can use; blue: shared rung; grey: none", fontsize=9)
save(fig, "ch41-fig07-ladder")

# Fig 8: design checks for three designs
ids = [c["id"] for c in R["checks"]["final"]["checks"]]
A = np.array([[1 if x["pass"] else 0 for x in R["checks"][k]["checks"]] for k in ("as_recorded", "final", "injected")])
fig, ax = plt.subplots(figsize=(11, 2.8))
ax.imshow(A, cmap=ListedColormap([CORAL, TEAL]), vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(len(ids))); ax.set_xticklabels(ids, fontsize=8)
ax.set_yticks(range(3)); ax.set_yticklabels([f"as recorded (v0.9): {R['checks']['as_recorded']['passed']}/16", f"final (v1.0): {R['checks']['final']['passed']}/16",
                                             f"v1.0 + unrecorded step: {R['checks']['injected']['passed']}/16"], fontsize=8.5)
for i in range(3):
    for j in range(len(ids)):
        ax.text(j, i, "pass" if A[i, j] else "FAIL", ha="center", va="center", fontsize=6.5, color="white")
ax.set_title("Sixteen design checks (D1 to D16) against three versions of the design", fontsize=10)
save(fig, "ch41-fig08-checks")

# Fig 9: the case end to end
fig, ax = plt.subplots(figsize=(11.5, 4.4))
cum = np.cumsum([h["usd"] for h in hops])
cols = [CLS[next((c["class"] for c in F if c["id"] == h["step"]), "CODE")] for h in hops]
ax.bar(range(len(hops)), [h["usd"] * 1000 for h in hops], color=cols)
ax2 = ax.twinx(); ax2.plot(range(len(hops)), cum * 1000, color=CH, lw=1.5, marker="o", ms=3); ax2.set_ylabel("cumulative, tenths of a cent")
ax.set_xticks(range(len(hops))); ax.set_xticklabels([h["step"] for h in hops], rotation=60, fontsize=7.5)
ax.set_ylabel("model cost of the hop, tenths of a cent")
ax.set_title(f"One synthetic case, twenty hops, one trace: ${R['case_final']['case_usd']:.4f} in model charges (simulated tokens), one letter sent after approval", fontsize=9.5)
save(fig, "ch41-fig09-case")

# Fig 10: Signature 1 at its final state
fig, ax = canvas(12.5, 6.6, 12.5, 7.2)
ax.text(0.1, 6.95, "Signature 1, final state: Halcyon's flow as it runs in the test environment", fontsize=10.5, fontweight="bold")
zone(ax, 0.15, 0.4, 12.2, 6.3, "Boundary: europe-west2, one perimeter, CMEK, audit to a locked sink", TEAL)
box(ax, 0.4, 5.6, 11.7, 0.6, "Spine: Workflows (deterministic): claim by business key, idempotency keys, checkpoints, callbacks with timeouts", IND, fs=8.5, bold=True)
for i, c in enumerate(F):
    x = 0.4 + i * 0.66; col = CLS[c["class"]]
    box(ax, x, 3.9, 0.6, 1.4, c["id"], col, fs=7, fill=0.25 if c["class"] != "CODE" else 0.12)
    arrow(ax, x + 0.3, 5.6, x + 0.3, 5.3)
box(ax, 0.4, 2.7, 5.6, 0.75, "Gateway: every model call; routes from recorded components only; budgets; signed ledger", IND, ls="--", fs=8)
box(ax, 6.3, 2.7, 5.8, 0.75, "MCP servers: cases, documents, screening, media, policy index, print and mail; one scope per tool", IND, ls="--", fs=8)
box(ax, 0.4, 1.5, 3.7, 0.85, "Evaluation harness, shadow\nexit rule, release gate", SKY, fs=8)
box(ax, 4.3, 1.5, 3.7, 0.85, "Traces and run capsules per case;\nevidence hash chain", SKY, fs=8)
box(ax, 8.2, 1.5, 3.9, 0.85, "Validated boundary (Ch 35 + ADR-041);\nladder R0 to R4 for every model step", SKY, fs=8)
ax.text(0.4, 0.6, "Indigo: code. Blue: rule. Lavender: single model call. Coral: agent. Teal: person.", fontsize=8)
save(fig, "ch41-fig10-signature1-final")
print("ok")
