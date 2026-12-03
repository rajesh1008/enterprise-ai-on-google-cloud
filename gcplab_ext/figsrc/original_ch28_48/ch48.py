"""Chapter 48 figures. No lab. Renames are from Google's release notes (22 April 2026, read 21 November 2026);
the four falls are from the run records of Chapters 7, 30, 42 and 43 (synthetic or simulated, as those chapters label them)."""
import sys, textwrap
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np

RENAMES = [("Vertex AI Platform", "Agent Platform", "the platform", "1, 40"),
           ("Vertex AI Agent Engine", "Agent Runtime", "where agents run", "16, 17"),
           ("Vertex AI Agent Engine Sessions", "Agent Platform Sessions", "conversation state", "16"),
           ("Vertex AI Agent Engine Memory Bank", "Agent Platform Memory Bank", "long-term memory", "17"),
           ("Vertex AI Search", "Agent Search", "enterprise retrieval", "19 to 21"),
           ("Vertex AI Vector Search 2.0", "Agent Retrieval", "vector retrieval", "19"),
           ("Vertex AI Studio", "Agent Studio", "prompt and agent design", "15, 38"),
           ("Gen AI evaluation service on Vertex AI", "Gen AI evals", "evaluation service", "30")]

if __name__ == "__main__":
    # Fig 1: durable vs renamed
    fig, ax = canvas(12, 5.6, 12, 5.8)
    ax.text(0.1, 5.55, "What will change and what will not: product names sit on top of an architecture that stays", fontsize=10.5, fontweight="bold")
    zone(ax, 0.2, 3.4, 11.6, 1.8, "Will be renamed, repackaged, re-priced (dated in run records)", CORAL)
    for i, t in enumerate(["Runtime\n(Agent Engine, now\nAgent Runtime)", "Retrieval\n(Search, Vector\nSearch, Agent Retrieval)", "Memory and sessions", "Studio and builders", "Models and versions", "Prices and tiers"]):
        box(ax, 0.4 + i * 1.9, 3.6, 1.75, 1.15, t, CORAL, fs=8.2)
    zone(ax, 0.2, 0.3, 11.6, 2.8, "Will not change (held in standards and decision records)", TEAL)
    for i, t in enumerate(["A data boundary\nwith named exits", "One identity\nper agent", "One door for\nevery call,\nwith a ledger", "Evaluation of the\ndeployed\nconfiguration", "Records that show\nwhat a reviewer saw", "A tested\nway out"]):
        box(ax, 0.4 + i * 1.9, 0.6, 1.75, 1.9, t, TEAL, fs=8.6)
    save(fig, "ch48-fig01-layers")

    # Fig 2: renames with the role unchanged
    fig, ax = canvas(12, 5.4, 12, 5.6)
    ax.text(0.1, 5.4, "Eight of the April 2026 renames: the name moved, the role and the controls around it did not (Google release notes, 22 April 2026)", fontsize=9.8, fontweight="bold")
    ax.text(2.1, 4.85, "Vertex AI name", ha="center", fontweight="bold", fontsize=9); ax.text(6.0, 4.85, "Agent Platform name", ha="center", fontweight="bold", fontsize=9)
    ax.text(9.9, 4.85, "Role (chapters)", ha="center", fontweight="bold", fontsize=9)
    for i, (a, b, r, c) in enumerate(RENAMES):
        y = 4.2 - i * 0.55
        box(ax, 0.2, y, 3.8, 0.42, a, G1, fs=8.3); box(ax, 4.4, y, 3.2, 0.42, b, IND, fs=8.3); box(ax, 8.0, y, 3.8, 0.42, f"{r} ({c})", TEAL, fs=8.3)
        arrow(ax, 4.0, y + 0.21, 4.4, y + 0.21)
    save(fig, "ch48-fig02-renames")

    # Fig 3: the four falls
    fig, axs = plt.subplots(1, 4, figsize=(13, 3.9))
    panels = [("Ch 7: perimeter dry run\nrequests that would be denied", ["v1 policy", "v2 policy"], [1133, 12], None, "requests (synthetic week)"),
              ("Ch 30: judge validation\nunsupported claims caught (%)", ["J0, shared\nprompt", "J2, code +\nrubric"], [100 * 7 / 21, 100 * 19 / 21], 70, "percent (simulated)"),
              ("Ch 42: go-live week\nGL-6, steps at full rung (%)", ["day 3", "day 4", "day 5"], [100, 60.9, 100], 95, "percent (simulated)"),
              ("Ch 43: model version change\nOP-2, S06 at full rung (%)", ["canary\nTuesday", "Wednesday,\nafter one fix"], [65, 100], 95, "percent (simulated)")]
    for ax, (t, xl, v, th, yl) in zip(axs, panels):
        cols = [CORAL if (th is not None and x < th) or (th is None and x > 100) else TEAL for x in v]
        ax.bar(range(len(v)), v, color=cols, width=0.6)
        for i, x in enumerate(v): ax.text(i, x * 1.02 + 1, f"{x:,.0f}" if x > 200 else f"{x:.1f}".rstrip("0").rstrip("."), ha="center", fontsize=8.5)
        if th: ax.axhline(th, color=CH, ls="--", lw=1); ax.text(len(v) - 0.5, th + 2, f"threshold {th}", ha="right", fontsize=7.5)
        ax.set_xticks(range(len(v))); ax.set_xticklabels(xl, fontsize=8); ax.set_title(t, fontsize=8.8); ax.set_ylabel(yl, fontsize=8)
        ax.set_ylim(0, max(v) * 1.2); [ax.spines[s].set_visible(False) for s in ("top", "right")]
    fig.suptitle("The scoreboard fell four times, each time where a control was being tested, and each fall is in a run record", fontsize=10)
    save(fig, "ch48-fig05-four-falls")

    # Fig 4: agents multiply, the gateway stays
    fig, ax = canvas(12, 5.2, 12, 5.4)
    ax.text(0.1, 5.25, "Agents will multiply; the door stays: whoever builds the agent, every model and tool call passes one recorded control point", fontsize=9.8, fontweight="bold")
    srcs = ["ADK agents\n(the platform team)", "LangGraph or other\nframework agents", "Low-code agents\n(business units)", "Partner agents\n(A2A)", "Coding agents\n(engineering)"]
    for i, t in enumerate(srcs): box(ax, 0.2, 4.15 - i * 0.92, 2.8, 0.72, t, IND, fs=8.5); arrow(ax, 3.0, 4.5 - i * 0.92, 4.6, 2.55)
    box(ax, 4.6, 1.6, 2.6, 1.9, "Gateway\nidentity, policy,\nbudget, route,\nledger", TEAL, fs=9.5, bold=True)
    for i, t in enumerate(["Models\n(pinned, regional)", "Tools and data\n(MCP servers, APIs)", "Other agents"]):
        box(ax, 8.6, 3.6 - i * 1.25, 3.0, 0.9, t, LAV, fs=8.7); arrow(ax, 7.2, 2.55, 8.6, 4.05 - i * 1.25)
    save(fig, "ch48-fig03-gateway")

    # Fig 5: protocols, what they carry and what stays with the firm
    fig, ax = canvas(12, 4.8, 12, 5.0)
    ax.text(0.1, 4.8, "Protocols carry messages between parties; the firm still has to decide who may call whom, record it and check the claims", fontsize=9.8, fontweight="bold")
    rows = [("MCP", "agent to tool and data", "Which tools exist and what they accept"),
            ("A2A", "agent to agent", "Which agents exist, their cards, tasks and messages"),
            ("AP2", "agent to payment", "Signed mandates: what the user authorized")]
    for i, (p, w, c) in enumerate(rows):
        y = 3.6 - i * 1.15
        box(ax, 0.2, y, 1.3, 0.85, p, IND, fs=10, bold=True); box(ax, 1.7, y, 2.6, 0.85, w, IND, fs=8.8); box(ax, 4.5, y, 3.4, 0.85, c, SKY, fs=8.6)
    box(ax, 8.3, 0.75, 3.5, 3.7, "Stays with the firm\n\nidentity of every caller\nallow lists and scopes\nthe ledger of every call\nchecking a peer's claims\nevaluation per agent\nthe perimeter", TEAL, fs=9)
    save(fig, "ch48-fig04-protocols")

    # Fig 6: next twelve months
    fig, ax = canvas(12, 4.0, 12, 4.2)
    ax.text(0.1, 4.0, "The reader's next twelve months: one quarter for each thing that does not change", fontsize=10.5, fontweight="bold")
    qs = [("Quarter 1", "Boundary and identity:\nperimeter in dry run,\none identity per agent,\nevery store's region known"),
          ("Quarter 2", "The door and the record:\ngateway on every call,\nledger reconciled to\nbilling, review records"),
          ("Quarter 3", "Evaluation:\nlabeled sets, severe\nerrors apart, judges\nwith measured agreement"),
          ("Quarter 4", "The way out:\nportability test run,\nmodel retirement drill,\nyear-end from records")]
    for i, (q, t) in enumerate(qs):
        box(ax, 0.2 + i * 2.95, 0.4, 2.75, 2.9, f"{q}\n\n{t}", [IND, TEAL, LAV, CORAL][i], fs=8.8)
    save(fig, "ch48-fig06-twelve-months")
    print("ok")
