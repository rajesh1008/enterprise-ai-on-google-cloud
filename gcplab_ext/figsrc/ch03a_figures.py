"""Figures for Chapter 3A, drawn only from runs/ch03a_dataeng_lab.json. Every number is from a run on
synthetic data; no figure shows a production measurement."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "figs")
OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((Path(__file__).parents[1] / "runs" / "ch03a_dataeng_lab.json").read_text())
INDIGO, LAV, TEAL, CORAL, GREY, AMBER = "#3949ab", "#d1c4e9", "#00897b", "#ef6c57", "#90a4ae", "#f9a825"
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "svg.hashsalt": "3a"})
META = {"Software": None}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150, metadata=META)
    plt.close(fig)


def box(ax, x, y, w, h, text, fc, ec="none", tc="black", lw=1.5, fs=8.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc)


def arrow(ax, x1, y1, x2, y2, c="#444"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color=c, lw=1.3))


# 3A.1 architecture
fig, ax = plt.subplots(figsize=(10, 6.2))
ax.set_xlim(0, 10); ax.set_ylim(0, 6.6); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.1, 0.1), 9.8, 5.4, boxstyle="round,pad=0.02", fc="#e0f2f1", ec=TEAL, lw=1.5))
ax.text(0.3, 5.25, "europe-west2 (London), CMEK, inside the Chapter 7 perimeter", color=TEAL, fontsize=9)
box(ax, 0.3, 5.75, 2.3, 0.7, "HCB mainframe\nCUSTREC, control totals", "white", GREY)
box(ax, 3.0, 5.75, 3.0, 0.7, "Mainframe CDC (vendor or Ch 28 layer)\nno Datastream source for z/OS", "white", GREY, fs=7.8)
box(ax, 0.4, 4.0, 2.4, 0.9, "Pub/Sub topic\nAvro schema, revisions\ndead-letter topic", LAV, INDIGO)
box(ax, 0.4, 2.6, 2.4, 0.9, "BigQuery subscription\nbronze: as delivered\n+ message metadata", "white", INDIGO)
box(ax, 3.3, 3.55, 3.0, 1.35, "Dataflow (Apache Beam)\ncontract by header, decode,\ndead-letter, canaries, quarantine,\ndedupe, latest by commit seq", INDIGO, tc="white")
box(ax, 7.0, 4.2, 2.6, 0.7, "silver: account state\npolicy tags, masking, RLS", "white", INDIGO)
box(ax, 7.0, 3.3, 2.6, 0.7, "gold: by product\nreconciled to HCB", "white", INDIGO)
box(ax, 7.0, 2.4, 2.6, 0.7, "ops: dead letters,\nquarantine, recon", "white", CORAL)
box(ax, 3.3, 2.0, 3.0, 1.0, "Knowledge Catalog\nquality scans, data products,\nlineage (30 days; own copy kept)", "white", TEAL)
box(ax, 0.4, 0.35, 2.8, 1.2, "Feature pipeline\npoint-in-time, 5A spec hash\noffline = online", "white", AMBER)
box(ax, 3.6, 0.35, 2.8, 1.2, "Corpus pipeline (Ch 23 registry)\nchunk provenance, content keys,\nreconciled to registry", "white", AMBER)
box(ax, 6.8, 0.35, 2.9, 1.2, "Iceberg archive (customer bucket)\ncontinuous query -> Pub/Sub\nfor agents (Ch 28)", "white", GREY)
arrow(ax, 2.6, 6.1, 3.0, 6.1); arrow(ax, 4.5, 5.75, 1.6, 4.9)
arrow(ax, 1.6, 4.0, 1.6, 3.5); arrow(ax, 2.8, 4.45, 3.3, 4.3)
arrow(ax, 6.3, 4.5, 7.0, 4.55); arrow(ax, 6.3, 4.0, 7.0, 3.65); arrow(ax, 6.3, 3.7, 7.0, 2.75, c=CORAL)
arrow(ax, 4.8, 3.55, 4.8, 3.0, c=TEAL)
arrow(ax, 9.6, 4.55, 9.75, 4.55, c=GREY); ax.plot([9.75, 9.75], [4.55, 1.75], color=GREY, lw=1.3)
arrow(ax, 9.75, 1.75, 9.5, 1.55, c=GREY)
save(fig, "fig_3A_1_architecture.png")

# 3A.2 the unannounced release
S = R["scenarios"]
names = [("S3_v4_unannounced_naive", "First extract\n(no contract)"),
         ("S3_v4_unannounced_governed", "Contract + canaries\n(v3 contract only)"),
         ("S3_v4_announced_governed_v3_and_v4_contracts", "Announced release\n(v3 and v4 contracts)")]
mis = [S[k]["against_synthetic_truth"]["rows_misread"] for k, _ in names]
dlq = [S[k]["dead_letters_open"] for k, _ in names]
qn = [S[k]["quarantined_rows"] for k, _ in names]
rec = [S[k]["reconciliation"]["overall"].replace("_", " ").lower() for k, _ in names]
qual = ["all pass" if S[k]["quality"]["all_passed"] else "fail" for k, _ in names]
fig, ax = plt.subplots(figsize=(9, 5.0))
x = range(len(names)); w = 0.26
b1 = ax.bar([i - w for i in x], mis, w, color=CORAL, label="silver rows with the wrong meaning")
b2 = ax.bar(list(x), dlq, w, color=AMBER, label="events dead-lettered")
b3 = ax.bar([i + w for i in x], qn, w, color=GREY, label="events quarantined (held, not published)")
for bars in (b1, b2, b3):
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 60, f"{int(b.get_height()):,}", ha="center", fontsize=8)
ax.set_xticks(list(x))
ax.set_xticklabels([f"{n}\n\nreconciliation: {rec[i]}\nquality rules: {qual[i]}" for i, (_, n) in enumerate(names)], fontsize=8.5)
ax.set_ylabel("count (synthetic day, 2,400 accounts)")
ax.set_ylim(0, max(qn) * 1.15)
ax.legend(fontsize=8, loc="upper left", frameon=False)
ax.spines[["top", "right"]].set_visible(False)
save(fig, "fig_3A_2_release.png")

# 3A.3 leakage
L = R["features"]["leakage_simulation"]
fig, ax = plt.subplots(figsize=(8, 4.0))
labels = ["point-in-time features", "latest-snapshot features"]
rep = [L["point_in_time"]["validation_auc_as_reported"], L["latest_snapshot"]["validation_auc_as_reported"]]
srv = [L["point_in_time"]["auc_on_serving_features"], L["latest_snapshot"]["auc_on_serving_features"]]
xx = range(2)
a = ax.bar([i - 0.18 for i in xx], rep, 0.36, color=LAV, edgecolor=INDIGO, label="AUC in the validation report")
b = ax.bar([i + 0.18 for i in xx], srv, 0.36, color=INDIGO, label="AUC on the features serving will see")
for bars in (a, b):
    for r_ in bars:
        ax.text(r_.get_x() + r_.get_width() / 2, r_.get_height() + 0.005, f"{r_.get_height():.3f}", ha="center", fontsize=8.5)
ax.set_xticks(list(xx)); ax.set_xticklabels(labels); ax.set_ylim(0.5, 1.05)
ax.set_ylabel("AUC, months 30-33 (synthetic)")
ax.legend(fontsize=8, loc="upper left", frameon=False)
ax.spines[["top", "right"]].set_visible(False)
save(fig, "fig_3A_3_leakage.png")

# 3A.4 corpus maintenance
C = R["corpus"]
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.9), gridspec_kw={"width_ratios": [1.1, 1]})
d = C["day_two"]
cats = ["unchanged", "metadata only", "new chunks", "deleted"]
vals = [d["unchanged"], d["metadata_only"], d["upsert"], d["delete"]]
ax1.barh(cats[::-1], vals[::-1], color=[CORAL, TEAL, AMBER, GREY])
for i, v in enumerate(vals[::-1]):
    ax1.text(v + 2, i, str(v), va="center", fontsize=8.5)
ax1.set_title("Governed incremental build, day two\n(chunks; held for four-eyes: " + ", ".join(h["doc_id"] for h in d["held"]) + ")", fontsize=9)
ax1.spines[["top", "right"]].set_visible(False)
n = C["naive_append_only"]
keys = [("withdrawn_still_indexed", "withdrawn still\nretrievable"), ("stale_version", "superseded\nversion"),
        ("acl_mismatch", "stale access\ngroup")]
ax2.bar([k[1] for k in keys], [n[k[0]] for k in keys], color=CORAL, label="append-only builder")
ax2.bar([k[1] for k in keys], [C["reconcile_v2"][k[0]] for k in keys], color=INDIGO, label="governed builder (zero)")
for i, k in enumerate(keys):
    ax2.text(i, n[k[0]] + 0.2, str(n[k[0]]), ha="center", fontsize=8.5)
ax2.set_title("Index-to-registry reconciliation findings (chunks)", fontsize=9)
ax2.legend(fontsize=8, frameon=False, loc="upper right", bbox_to_anchor=(1.0, 1.0)); ax2.set_ylim(0, max(n[k[0]] for k in keys) * 1.3)
ax2.spines[["top", "right"]].set_visible(False)
save(fig, "fig_3A_4_corpus.png")
print("ok")
