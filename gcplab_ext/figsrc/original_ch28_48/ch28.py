"""Figures for Chapter 28. Render: python ch28.py (reads gcplab/runs/ch28_integration_lab.json)."""
import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
R = json.load(open("/workspace/book/lab/gcplab/runs/ch28_integration_lab.json"))
S = R["summary"]

# 28.1 landscape
fig, ax = canvas(9, 6.8, 10, 7.6)
zone(ax, 0.2, 3.9, 4.6, 3.5, "Google Cloud, inside the perimeter (europe-west2)", IND)
zone(ax, 5.2, 3.9, 4.6, 3.5, "Halcyon data center (Manchester)", TEAL)
zone(ax, 5.2, 0.3, 4.6, 3.2, "Microsoft tenant (Entra ID, Teams)", LAV)
zone(ax, 0.2, 0.3, 4.6, 3.2, "Integration layer (Cloud Run, ACL)", SKY)
box(ax, 0.5, 5.6, 1.9, 1.0, "Workflows\nthe spine", IND)
box(ax, 2.7, 5.6, 1.9, 1.0, "Letter reader\n(agent step)", LAV)
box(ax, 0.5, 4.2, 4.1, 0.9, "Gateway (Chapter 26): budget, token, ledger", IND)
box(ax, 0.5, 1.9, 1.9, 1.1, "Anti-corruption\nlayer", SKY, fs=8.5)
box(ax, 2.7, 1.9, 1.9, 1.1, "Cloud Tasks\n3 per second", SKY, fs=8.5)
box(ax, 0.5, 0.6, 4.1, 0.9, "Token exchange: act chain, case, corr", IND, fs=8.5)
box(ax, 5.5, 5.9, 1.9, 1.0, "HCB core banking\n(mainframe)", TEAL, fs=8.5)
box(ax, 7.7, 5.9, 1.9, 1.0, "Case system\n(REST, on prem)", TEAL, fs=8.5)
box(ax, 5.5, 4.3, 4.1, 1.0, "Correspondence archive (returns PDF)", TEAL, fs=8.5)
box(ax, 5.5, 1.9, 1.9, 1.1, "Entra token\nendpoint", LAV, fs=8.5)
box(ax, 7.7, 1.9, 1.9, 1.1, "Teams channel\nnoc-reviewers", LAV, fs=8.5)
arrow(ax, 2.6, 4.2, 2.6, 3.05, IND)
arrow(ax, 4.6, 2.5, 5.5, 6.2, TEAL, text="Interconnect", off=(-0.2, 0.3))
arrow(ax, 4.6, 2.3, 5.5, 4.7, TEAL)
arrow(ax, 4.6, 2.2, 7.7, 6.0, TEAL, ls=":")
arrow(ax, 4.6, 1.1, 5.5, 2.3, LAV, ls="--", text="Google ID token", off=(0, -0.35))
arrow(ax, 7.4, 2.45, 7.7, 2.45, LAV)
ax.text(5, 7.5, "Figure 28.1  Four systems, one integration layer", ha="center", fontsize=11, fontweight="bold", color=CH)
save(fig, "ch28-fig01-landscape")

# 28.2 identity outward: sequence
fig, ax = canvas(9, 6.4, 10, 7.4)
cols = {"Spine": 0.8, "Gateway": 2.4, "ACL": 4.0, "Mainframe facade": 5.6, "Case system": 7.1, "Entra": 8.5, "Teams": 9.6}
for n, x in cols.items():
    ax.text(x, 6.9, n, ha="center", fontsize=8.5, fontweight="bold", color=CH); ax.plot([x, x], [0.4, 6.7], color=G1, lw=1, ls=":")
steps = [("Spine", "Gateway", "call lookup(case=CASE-0007)", IND, "-"), ("Gateway", "ACL", "token: sub spine, act [reader], case, corr", IND, "-"),
         ("ACL", "Mainframe facade", "mTLS + RACF HALAIFL1 + headers case, corr", TEAL, "-"),
         ("Mainframe facade", "ACL", "CUSTREC 64 bytes, EBCDIC", TEAL, "--"),
         ("ACL", "Case system", "token aud cases, scp cases.note, case, act", IND, "-"),
         ("ACL", "Entra", "Google ID token iss/sub/aud", LAV, "-"), ("Entra", "ACL", "app-only token (no user)", LAV, "--"),
         ("ACL", "Teams", "card + client-request-id = corr", LAV, "-")]
y = 6.3
for a, b, t, c, ls in steps:
    arrow(ax, cols[a], y, cols[b], y, c, ls=ls); ax.text((cols[a] + cols[b]) / 2, y + 0.1, t, fontsize=7.2, ha="center", color=CH); y -= 0.72
ax.text(5, 0.1, "Solid: request. Dashed: response. Every system's own log receives principal, case and correlation id.", ha="center", fontsize=8, color=CH)
ax.text(5, 7.3, "Figure 28.2  Identity propagated outward, hop by hop", ha="center", fontsize=11, fontweight="bold", color=CH)
save(fig, "ch28-fig02-identity")

# 28.3 ACL layers
fig, ax = canvas(8.5, 6, 10, 7.2)
box(ax, 0.5, 5.6, 9, 1.0, "Bytes: 64-byte CUSTREC record, EBCDIC cp037, zoned decimal with overpunch, Julian date", TEAL)
box(ax, 0.5, 4.2, 9, 1.0, "Fields: copybook offsets; length checked; codepage decoded", SKY)
box(ax, 0.5, 2.8, 9, 1.0, "Values: STATUS in {A,D,F,B}; ARR_IND in {Y,N}; overpunch and date parsed; golden accounts agree", IND)
box(ax, 0.5, 1.4, 6.0, 1.0, "Domain: CustomerStanding (status, arrears, balance_pence, as_of, source)", IND, fill=0.2)
box(ax, 6.9, 1.4, 2.6, 1.0, "Quarantine:\nperson + incident", CORAL, ls="--")
for y1, y2 in ((5.6, 5.2), (4.2, 3.8), (2.8, 2.4)):
    arrow(ax, 3.5, y1, 3.5, y2, CH)
arrow(ax, 7.5, 2.8, 8.2, 2.4, CORAL, ls="--", text="any check fails", off=(0.9, 0.0))
box(ax, 0.5, 0.2, 6.0, 0.8, "The flow sees only the domain model", G1, fill=0.25)
ax.text(5, 7.0, "Figure 28.3  The anti-corruption layer, by layer", ha="center", fontsize=11, fontweight="bold", color=CH)
save(fig, "ch28-fig03-acl")

# 28.4 results: harmful letters
import numpy as np
fig, ax = plt.subplots(figsize=(8, 5))
rels = ["v3", "v4-arr", "v4-status"]; cfgs = ["C1", "C2", "C3"]; colors = [CORAL, SKY, IND]; hatches = ["//", "", ".."]
w = 0.26
for i, c in enumerate(cfgs):
    vals = [S[f"{c}_{r}"]["harmful"] for r in rels]
    held = [S[f"{c}_{r}"]["held_for_person_beyond_truth"] for r in rels]
    b = ax.bar(np.arange(3) + (i - 1) * w, vals, w, color=colors[i], hatch=hatches[i], edgecolor=CH, label=f"{c} harmful")
    for x, v, h in zip(np.arange(3) + (i - 1) * w, vals, held):
        ax.text(x, v + 0.4, f"{v}\n(held {h})", ha="center", fontsize=7.5)
ax.set_xticks(range(3)); ax.set_xticklabels(["v3 (documented)", "v4-arr (ARR_IND recoded)", "v4-status (D = deceased)"])
ax.set_ylabel("Letters with a harmful route (of 48)"); ax.set_ylim(0, 31); ax.legend(frameon=False)
ax.set_title("Figure 28.4  Harmful routes by configuration and release\n(gcplab, deterministic, 48 synthetic letters; 'held' = extra cases sent to a person)", fontsize=10)
save(fig, "ch28-fig04-harm")

# 28.5 golden timeline
fig, ax = plt.subplots(figsize=(8.5, 3.6))
rows = R["rows"]["C3_v4-status"]
for i, r in enumerate(rows):
    g = r["got"]; c = TEAL if not g.startswith("PERSON") else (CORAL if "recalled" in g else (SKY if "quarantine" in g else LAV))
    ax.add_patch(plt.Rectangle((i + 0.5, 0), 0.9, 1, color=c, ec="white"))
ax.axvline(20.95, color=CORAL, ls="--"); ax.text(21, 1.25, "release v4-status lands", color=CORAL, fontsize=8)
for gck in (0, 12, 24, 36, 48):
    ax.plot(gck + 0.95, -0.25, marker="^", color=IND, ms=9)
ax.text(0, -0.75, "triangles: golden-account checks (before the batch, then every 12 lookups); the check after letter 24 fails", fontsize=8, color=IND)
ax.set_xlim(0, 49.5); ax.set_ylim(-1, 1.6); ax.set_yticks([]); ax.set_xlabel("letter (in processing order)")
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=TEAL, label="automated"), Patch(color=CORAL, label="recalled to a person"), Patch(color=SKY, label="quarantined / breaker"), Patch(color=LAV, label="person by design")], ncol=4, fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(0, 1.35))
ax.set_title("Figure 28.5  C3 under v4-status: detection at the next golden check, then recall", fontsize=10, pad=24)
save(fig, "ch28-fig05-golden")

# 28.6 pacing
fig, ax = plt.subplots(figsize=(8, 4))
c1, c2 = S["C1_v3"], S["C2_v3"]
labels = ["Mainframe calls", "SYSTEM BUSY", "Immediate retries", "Silent defaults", "Virtual seconds"]
v1 = [c1["hcb_calls"], c1["hcb_busy"], c1["immediate_retries"], c1["silent_defaults"], c1["virtual_seconds"]]
v2 = [c2["hcb_calls"], c2["hcb_busy"], c2["immediate_retries"], c2["silent_defaults"], c2["virtual_seconds"]]
x = np.arange(len(labels))
ax.bar(x - 0.2, v1, 0.4, color=CORAL, hatch="//", edgecolor=CH, label="C1 burst, 25 per second")
ax.bar(x + 0.2, v2, 0.4, color=TEAL, edgecolor=CH, label="C2 paced, 3 per second")
for xi, a, b in zip(x, v1, v2):
    ax.text(xi - 0.2, a + 2, str(a), ha="center", fontsize=8); ax.text(xi + 0.2, b + 2, str(b), ha="center", fontsize=8)
ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8.5); ax.legend(frameon=False)
ax.set_title("Figure 28.6  48 lookups against a system that takes 4 per second", fontsize=10)
save(fig, "ch28-fig06-pacing")

# 28.7 attribution
fig, ax = plt.subplots(figsize=(7, 3.2))
systems = ["core_banking", "cases", "m365", "archive"]
mat = []
for c in ("C1_v3", "C3_v3"):
    row = []
    for s in systems:
        a, b = S[c]["attribution"][s].split("/"); row.append(int(a) / int(b))
    mat.append(row)
ax.imshow(mat, cmap="RdYlGn", vmin=0, vmax=1)
for i in range(2):
    for j, s in enumerate(systems):
        ax.text(j, i, S[["C1_v3", "C3_v3"][i]]["attribution"][s], ha="center", va="center", fontsize=10, fontweight="bold")
ax.set_xticks(range(4)); ax.set_xticklabels(["Core banking", "Case system", "Microsoft 365", "Archive"])
ax.set_yticks(range(2)); ax.set_yticklabels(["C1 direct", "C3 propagated"])
ax.set_title("Figure 28.7  System-side audit records joinable to principal, case and correlation id", fontsize=10)
save(fig, "ch28-fig07-attribution")

# 28.8 scoreboard
fig, ax = canvas(8.5, 4.6, 10, 5.2)
rowsb = [("IN-1 harmful routes after an upstream change", "0", "0 in C3 for all three releases; C2 4 under v4-status"),
         ("IN-2 silent defaults on a failed lookup", "0", "0 in C2/C3; 36 in C1"),
         ("IN-3 audit records joinable end to end", "100%", "100% on all four systems in C3"),
         ("IN-4 long-lived secrets to Microsoft", "0", "0 (federated credential); C1 used a stored secret"),
         ("IN-5 upstream releases with a change notice", "All", "Illustrative: process agreed, not yet measured"),
         ("IN-6 cases held by the ACL that were fine", "Watch", "39 under v4-arr; 28 under v4-status (C3)")]
y = 4.4
ax.text(0.2, 4.9, "Measure", fontweight="bold", fontsize=9); ax.text(5.0, 4.9, "Target", fontweight="bold", fontsize=9); ax.text(6.0, 4.9, "Status (gcplab, 21 Nov 2026)", fontweight="bold", fontsize=9)
for m, t, s in rowsb:
    col = TEAL if s.startswith(("0 in C3", "0 in C2", "100%", "0 (")) else (CORAL if t == "Watch" else LAV)
    ax.add_patch(plt.Rectangle((0.1, y - 0.3), 9.8, 0.62, color=col, alpha=0.15))
    ax.text(0.2, y, m, fontsize=8.5, va="center"); ax.text(5.0, y, t, fontsize=8.5, va="center"); ax.text(6.0, y, s, fontsize=7.8, va="center")
    y -= 0.72
ax.set_title("Figure 28.8  Halcyon's integration scoreboard", fontsize=10)
save(fig, "ch28-fig08-scoreboard")
print("done")
