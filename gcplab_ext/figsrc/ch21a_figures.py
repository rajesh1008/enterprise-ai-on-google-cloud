"""Figures for Chapter 21A, drawn only from runs/ch21a_kg_lab.json. Every number is from a run on synthetic data;
no figure shows a production measurement."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "figs")
OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((Path(__file__).parents[1] / "runs" / "ch21a_kg_lab.json").read_text())
INDIGO, LAV, TEAL, CORAL, GREY, AMBER = "#3949ab", "#d1c4e9", "#00897b", "#ef6c57", "#90a4ae", "#f9a825"
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "svg.hashsalt": "21a"})
META = {"Software": None}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150, metadata=META)
    plt.close(fig)


def box(ax, x, y, w, h, text, fc, ec="none", tc="black", lw=1.5, fs=8.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc)


def arrow(ax, x1, y1, x2, y2, c="#444", text=None):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color=c, lw=1.3))
    if text:
        ax.text((x1 + x2) / 2 + 0.08, (y1 + y2) / 2, text, fontsize=8.5, color=c)


# 21A.1 pipeline and graph
g = R["graph"]
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")
box(ax, 0.2, 4.6, 2.2, 1.1, f"Sources\n{R['world']['documents']} documents\n{R['world']['crm_records']} CRM records\nscreening lists", "white", GREY)
box(ax, 2.8, 4.6, 2.2, 1.1, "Extraction\nregistry: structured\ncustomer documents:\nrules (Document AI later)", LAV, INDIGO)
box(ax, 5.4, 4.6, 2.2, 1.1, "Entity resolution\nblocking, scoring, bands,\ncannot-link on birth date,\ngraph context", LAV, INDIGO)
box(ax, 8.0, 4.6, 1.8, 1.1, "Quality checks\nontology, sums,\nconflicts, cycles", "white", CORAL)
for x in (2.4, 5.0, 7.6):
    arrow(ax, x, 5.15, x + 0.4, 5.15)
box(ax, 2.2, 1.9, 5.6, 2.0, f"Property graph (Spanner Graph in production)\n{g['nodes']['Person']} people, {g['nodes']['Company']} companies, {g['nodes']['Trust']} trust; "
    f"{sum(g['edges'].values())} relationships\nevery edge: valid time, recorded time, evidence documents,\nmethod, sensitivity "
    f"(registry {g['edges_by_sensitivity']['registry']}, customer {g['edges_by_sensitivity']['customer']}, investigation {g['edges_by_sensitivity']['investigation']})",
    INDIGO, tc="white", fs=8.6)
arrow(ax, 6.5, 4.55, 5.5, 3.95)
box(ax, 0.2, 0.2, 2.9, 1.2, "Role filter first\nanalyst, RM: registry + customer\nfinancial crime, MLRO: + investigation", "#fff8e1", AMBER)
box(ax, 3.5, 0.2, 3.0, 1.2, "Investigation agent\ntraverse as of a date, UBO policy,\nscreen, decide route", TEAL, tc="white")
box(ax, 6.9, 0.2, 2.9, 1.2, "Evidence pack\npaths, documents + SHA-256,\nER decisions, snapshot hash", "white", TEAL)
arrow(ax, 3.1, 0.8, 3.5, 0.8); arrow(ax, 6.5, 0.8, 6.9, 0.8); arrow(ax, 5.0, 1.85, 5.0, 1.45)
save(fig, "fig_21A_1_pipeline.png")

# 21A.2 CL03 under two attribution methods
fig, ax = plt.subplots(figsize=(10, 5.2))
ax.set_xlim(0, 10); ax.set_ylim(0, 5.4); ax.axis("off")
box(ax, 0.4, 4.1, 2.2, 0.8, "Victor Lindqvist", "white", INDIGO)
box(ax, 3.2, 4.1, 2.2, 0.8, "Amara Osei", "white", INDIGO)
box(ax, 1.6, 2.3, 2.8, 0.9, "Calder Holdings Limited\n(Jersey; customer documents only)", LAV, INDIGO)
box(ax, 5.6, 2.3, 2.0, 0.9, "Megan Holt", "white", INDIGO)
box(ax, 3.0, 0.4, 3.4, 0.9, "Calder Valley Foods Ltd (CL03)", INDIGO, tc="white")
arrow(ax, 1.5, 4.1, 2.4, 3.2, text="60%"); arrow(ax, 4.3, 4.1, 3.6, 3.2, text="40%")
arrow(ax, 3.0, 2.3, 4.2, 1.3, text="70%"); arrow(ax, 6.6, 2.3, 5.4, 1.3, text="30%")
rows = [("", "multiplied", "majority stake"), ("Victor", "42%", "70%"), ("Amara", "28%", "not attributed"), ("Megan", "30%", "30%")]
for i, (a, b_, c) in enumerate(rows):
    w = "bold" if i == 0 else "normal"
    ax.text(6.3, 4.8 - i * 0.42, a, fontsize=9, weight=w); ax.text(7.2, 4.8 - i * 0.42, b_, fontsize=9, weight=w)
    ax.text(8.3, 4.8 - i * 0.42, c, fontsize=9, weight=w)
ax.text(7.0, 0.6, "Over 25% under either method\nis identified (ADR-021A):\nall three people.", fontsize=8.6, color=CORAL)
save(fig, "fig_21A_2_cl03_methods.png")

# 21A.3 entity resolution: pairwise precision by threshold
er = R["entity_resolution"]["curves"]
fig, ax = plt.subplots(figsize=(8.5, 4.6))
lab = {"name_dob_postcode_cannot_link": ("name + birth date + postcode, cannot-link", INDIGO, "-"),
       "no_cannot_link": ("same score, no cannot-link", AMBER, "--"),
       "name_only": ("name only", CORAL, "-.")}
for k, (t, c, ls) in lab.items():
    xs = [r["threshold"] for r in er[k]]
    ax.plot(xs, [r["precision"] for r in er[k]], ls, color=c, marker="o", ms=3.5, label=f"precision: {t}")
xs = [r["threshold"] for r in er["name_dob_postcode_cannot_link"]]
ax.plot(xs, [r["recall"] for r in er["name_dob_postcode_cannot_link"]], ":", color=TEAL, marker="s", ms=3, label="recall: full score")
ax.set_xlabel("match threshold"); ax.set_ylabel("pairwise precision / recall"); ax.set_ylim(0, 1.05)
ax.legend(fontsize=8, loc="center left"); ax.grid(alpha=0.3)
ax.set_title(f"{R['entity_resolution']['mentions']} structured mentions of {R['entity_resolution']['distinct_people']} synthetic people", fontsize=9.5)
save(fig, "fig_21A_3_entity_resolution.png")

# 21A.4 vector-only, vector with chaining, GraphRAG
s = R["retrieval"]["summary"]
kinds = [("ubo_current", "who owns it now"), ("ubo_temporal", "who owned it then"), ("pep_link", "PEP within one link"),
         ("registered_office", "registered office")]
arms = [("vector", "vector only", GREY), ("vector_chain", "vector + chained searches", AMBER), ("graphrag", "GraphRAG", INDIGO)]
fig, ax = plt.subplots(figsize=(9.5, 4.8))
for j, (a, t, c) in enumerate(arms):
    xs = [i + (j - 1) * 0.26 for i in range(len(kinds))]
    acc = [s[k][a]["accuracy"] for k, _ in kinds]
    lo = [s[k][a]["accuracy"] - s[k][a]["wilson95"][0] for k, _ in kinds]
    hi = [s[k][a]["wilson95"][1] - s[k][a]["accuracy"] for k, _ in kinds]
    ax.bar(xs, acc, 0.25, color=c, label=t, yerr=[lo, hi], capsize=3, error_kw={"lw": 0.8})
    if a == "graphrag":
        ab = [s[k][a]["abstained"] / s[k]["n"] for k, _ in kinds]
        ax.bar(xs, ab, 0.25, bottom=acc, color="white", edgecolor=INDIGO, hatch="///", label="GraphRAG abstained")
ax.set_xticks(range(len(kinds))); ax.set_xticklabels([f"{t}\n(n={s[k]['n']})" for k, t in kinds])
ax.set_ylabel("share answered correctly (95% Wilson)"); ax.set_ylim(0, 1.12); ax.legend(fontsize=8, ncol=2, loc="upper left")
save(fig, "fig_21A_4_graphrag_vs_vector.png")
print("ok")
