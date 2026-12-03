import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
from collections import Counter, defaultdict
plt.rcParams["text.parse_math"] = False
D = json.load(open("/workspace/book/lab/gcplab/runs/ch38_citizen.json"))
F = D["final"]; CL = D["classification"]; ARTS = D["artifacts"]

# Fig 1: the low-code tooling, who builds and where it is governed
fig, ax = canvas(11.5, 5.8, 11.5, 6.8)
heads = ["Tool", "Who builds, what it makes", "Runs as, reaches", "Admin control"]
rows = [("Workspace Studio\n(Workspace)", "any enabled user;\nflows from a starter and steps", "the owner; Gmail, Chat, Drive,\nSheets, Calendar, webhooks", "service on/off by OU; collaboration\nsteps; approvals; DLP for Studio"),
        ("Workflow Builder\n(Gemini Enterprise)", "any app user; chat agents and\nworkflows, no-code or visual", "connectors the admin provisioned;\nschedule, event and manual triggers", "app toggles for chat agents and\nworkflows; sharing approval"),
        ("Skills\n(Gemini Enterprise, Studio)", "any user; reusable\ninstructions", "the user's own session", "enable skills; skill sharing\nwith or without approval"),
        ("ADK on Agent Runtime\n(Agent Platform)", "engineers; code, tests,\nCI/CD (Chapters 12, 16 and 34)", "its own identity; registered in\nGemini Enterprise by an admin", "IAM, VPC-SC, Model Armor in code;\nregistration by admin")]
cols = [TEAL, TEAL, TEAL, IND]
for j, h in enumerate(heads):
    box(ax, 0.15 + j * 2.85, 5.75, 2.7, 0.6, h, IND, fs=9.5, bold=True, fill=0.25)
for i, r in enumerate(rows):
    for j, t in enumerate(r):
        box(ax, 0.15 + j * 2.85, 4.5 - i * 1.35, 2.7, 1.15, t, cols[i] if j else (cols[i]), fs=7.8, bold=(j == 0))
ax.text(0.15, 0.08, "Teal: citizen tooling. Indigo: the engineered path. Product facts from Google's documentation, read 21 Nov 2026.", fontsize=8, color=G1)
save(fig, "ch38-fig01-tooling")

# Fig 2: the line
fig, ax = canvas(11, 5.6, 11, 6.6)
box(ax, 0.2, 4.6, 3.2, 1.4, "Zone A: personal\nacts only for its owner;\nreads what the owner can;\nwrites to the owner, drafts", TEAL, fs=8.5)
box(ax, 3.9, 4.6, 3.2, 1.4, "Zone B: registered citizen\nshared, scheduled or writes\nto colleagues; register entry,\nowner and deputy, weekly diff", SKY, fs=8.5)
box(ax, 7.6, 4.6, 3.2, 1.4, "Zone C: engineered\nbuilt, tested, owned and\nmonitored by engineering;\nmodel inventory entry", IND, fs=8.5)
arrow(ax, 3.4, 5.3, 3.9, 5.3); arrow(ax, 7.1, 5.3, 7.6, 5.3)
lines = [("Data", "a Restricted source; a customer-data connector (CRM, core banking);\na confidential knowledge file in a shared agent"),
         ("Actions", "a write to a system of record; data sent to an external system"),
         ("Customers", "output that reaches a customer with no person reading it;\na customer process the bank runs many times (promotion)")]
for i, (k, t) in enumerate(lines):
    y = 3.2 - i * 1.15
    box(ax, 0.2, y, 1.8, 0.9, k, CORAL, fs=10, bold=True, fill=0.25)
    box(ax, 2.2, y, 8.6, 0.9, t, CORAL, fs=8.5)
ax.text(0.2, 4.25, "Crossing any one line moves an agent to zone C:", fontsize=9.5, fontweight="bold")
save(fig, "ch38-fig02-the-line")

# Fig 3: inventory funnel
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.4), gridspec_kw={"width_ratios": [1.1, 1]})
z = F["zones"]
kinds = ["Workflow Builder agent", "Workspace Studio flow"]
for i, zz in enumerate(["A", "B", "C"]):
    vals = [sum(1 for a in ARTS if a["kind"] == k and CL[a["id"]][0] == zz) for k in kinds]
    a1.barh([f"Zone {zz}"], [vals[0]], color=TEAL); a1.barh([f"Zone {zz}"], [vals[1]], left=[vals[0]], color=SKY)
    a1.text(sum(vals) + 1, i, f"{sum(vals)}", va="center", fontsize=9)
a1.set_xlim(0, 68); a1.invert_yaxis(); a1.set_title(f"{F['artifacts_inventoried']} artifacts found: {F['agents_workflow_builder']} agents (teal), {F['flows_studio']} flows (blue)", fontsize=9)
steps = [("zone B artifacts", D["register"]["zone_b_artifacts"]), ("retired by consolidation", F["retired_by_consolidation"]),
         ("register entries", F["register_entries"]), ("after promotion", F["register_entries_after_promotion"])]
a2.bar(range(4), [s[1] for s in steps], color=[SKY, G1, IND, TEAL])
for i, s in enumerate(steps):
    a2.text(i, s[1] + 0.8, str(s[1]), ha="center", fontsize=9)
a2.set_xticks(range(4)); a2.set_xticklabels([s[0] for s in steps], fontsize=8, rotation=12)
a2.set_title("The register: one team version where a purpose is built 3+ times", fontsize=9)
save(fig, "ch38-fig04-inventory")

# Fig 4: purposes by zone
fig, ax = plt.subplots(figsize=(11, 5))
by = defaultdict(Counter)
for a in ARTS:
    by[a["purpose"]][CL[a["id"]][0]] += 1
ps = sorted(by, key=lambda p: -sum(by[p].values()))
left = [0] * len(ps)
for zz, c in (("A", TEAL), ("B", SKY), ("C", CORAL)):
    v = [by[p][zz] for p in ps]
    ax.barh(ps, v, left=left, color=c, label=f"zone {zz}"); left = [l + x for l, x in zip(left, v)]
for i, p in enumerate(ps):
    if p in D["promoted"]:
        ax.text(left[i] + 0.3, i, "promoted", va="center", fontsize=8, color=IND, fontweight="bold")
ax.invert_yaxis(); ax.legend(fontsize=8, loc="lower right"); ax.set_xlabel("artifacts (agents and flows)")
ax.set_title("What was built, by purpose and zone (simulated; Chapters 36 and 37 inventories)", fontsize=9.5, loc="left")
save(fig, "ch38-fig05-purposes")

# Fig 5: promotion scores
fig, ax = plt.subplots(figsize=(10, 4.8))
S = D["promotion_scores"][:12]
ax.barh([s["purpose"] for s in S], [s["score"] for s in S], color=[IND if s["purpose"] in D["promoted"] else G1 for s in S])
for i, s in enumerate(S):
    ax.text(s["score"] + 0.6, i, f"{s['builds']} builds, {s['teams']} team{'s' if s['teams'] != 1 else ''}{', to customers' if s['to_customers'] else ''}{', customer data' if s['customer_data'] else ''}", va="center", fontsize=7.5)
ax.invert_yaxis(); ax.set_xlim(0, max(s["score"] for s in S) * 1.6)
ax.set_title("Promotion score = builds x 2 if output goes to customers x 2 if it reads customer data; capacity three a quarter", fontsize=9, loc="left")
save(fig, "ch38-fig03-promotion")

# Fig 6: injected connector
fig, ax = plt.subplots(figsize=(11, 3.8))
order = ["none", "quarterly_attestation", "weekly_register_diff", "daily_admin_log_check", "connector_in_engineered_app_only"]
labels = ["no detection", "quarterly attestation", "weekly register diff (Mon 09:00)", "daily admin log check (07:00)", "CRM connector in engineered app only"]
sc = {s["detection"]: s for s in D["scenarios"]}
for i, k in enumerate(order):
    s = sc[k]
    for g in s.get("digests", []):
        ax.plot(g["day"], i, "o", color=CORAL, ms=4 + g["clients"] / 3)
    ax.text(30.3, i, f"{s['person_client_exposures']:,} person-client exposures", va="center", fontsize=8)
    if s.get("detected_day"):
        ax.plot(s["detected_day"], i, "|", color=IND, ms=16, mew=2)
ax.axvline(9 + 16.33 / 24, color=CH, ls=":"); ax.text(9.8, 4.45, "connector added, day 9 16:20", fontsize=8)
ax.set_yticks(range(5)); ax.set_yticklabels(labels, fontsize=8); ax.set_xlim(8, 37); ax.set_ylim(-0.6, 4.8); ax.invert_yaxis()
ax.set_xticks(range(8, 31, 2)); ax.set_xlabel("day of the month (day 0 a Monday); dots are 08:00 digests carrying CRM notes, size = clients")
ax.set_title("A citizen workflow starts calling a customer-data connector (simulated)", fontsize=9.5, loc="left")
save(fig, "ch38-fig06-injection")

# Fig 7: the agent that grew up
fig, ax = plt.subplots(figsize=(11, 4.2))
E = D["evaluation"]; vs = ["citizen", "engineered_v1", "engineered_v2", "engineered_v2_fresh_2000"]
names = ["citizen version\n(1,000 cases)", "engineered v1\n(1,000)", "engineered v2\n(1,000)", "engineered v2\n(fresh 2,000)"]
import numpy as np
x = np.arange(4); w = 0.26
cc = [E[v]["failures"]["cross_client"] / E[v]["cases"] * 100 for v in vs]
fs_ = [E[v]["factual_slip_upper95"] * 100 for v in vs]; mw = [E[v]["missing_required_wording_upper95"] * 100 for v in vs]
ax.bar(x - w, cc, w, color=CORAL, label="another client's details (gate: zero)")
ax.bar(x, fs_, w, color=SKY, label="factual slip, 95% upper bound (gate 2.0%)")
ax.bar(x + w, mw, w, color=LAV, label="missing required wording, 95% upper bound (gate 2.5%)")
ax.axhline(2.0, color=SKY, ls="--", lw=1); ax.axhline(2.5, color=LAV, ls="--", lw=1)
for i, v in enumerate(vs):
    ax.text(i, max(cc[i], fs_[i], mw[i]) + 0.35, "passes" if E[v]["passes_gates"] else "fails", ha="center", fontsize=9, color=TEAL if E[v]["passes_gates"] else CORAL, fontweight="bold")
ax.set_ylim(0, 7.6); ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8); ax.set_ylabel("percent of cases"); ax.legend(fontsize=7.5, loc="upper right")
ax.set_title("Complaint acknowledgment: citizen and engineered versions against the promotion gates (illustrative error rates, seeded evaluation)", fontsize=9, loc="left")
save(fig, "ch38-fig07-grew-up")

# Fig 8: scoreboard
inj = sc
rows = [("CA-1", "Citizen agent policy with three lines adopted", "zones A/B/C; ADR-038", "met"),
        ("CA-2", "Everything built is inventoried", f"{F['artifacts_inventoried']} artifacts; {F['register_entries']} register entries, {F['register_entries_after_promotion']} after promotion", "met"),
        ("CA-3", "Three purposes promoted to engineering", ", ".join(D["promoted"]), "met"),
        ("CA-4", "Promoted agent passes gates on a fresh set", "v2 on fresh 2,000: 0 cross-client; bounds under gates", "met"),
        ("CA-5", "Customer-data connector unreachable by citizen agents", f"engineered app only: 0 exposures (weekly diff {inj['weekly_register_diff']['person_client_exposures']:,})", "met"),
        ("CA-6", "Live tenant evidence (connector change in audit log; exports)", "not run; inventory and logs simulated", "open"),
        ("CA-7", "Evaluation on real complaint cases", "synthetic cases; error rates assumed", "open")]
fig, ax = plt.subplots(figsize=(11.5, 3.9)); ax.axis("off")
for i, r in enumerate(rows):
    y = 1 - (i + 1) / (len(rows) + 1); c = TEAL if r[3] == "met" else CORAL
    ax.add_patch(plt.Rectangle((0, y - 0.04), 0.012, 0.08, color=c, transform=ax.transAxes))
    ax.text(0.02, y, r[0], fontsize=8.5, va="center", fontweight="bold", transform=ax.transAxes)
    ax.text(0.08, y, r[1], fontsize=8, va="center", transform=ax.transAxes)
    ax.text(0.47, y, r[2], fontsize=7.8, va="center", transform=ax.transAxes)
    ax.text(0.95, y, r[3], fontsize=8.5, va="center", color=c, transform=ax.transAxes)
ax.set_title("Chapter 38 scoreboard (simulated)", fontsize=9.5, loc="left")
save(fig, "ch38-fig08-scoreboard")
print("ok")
