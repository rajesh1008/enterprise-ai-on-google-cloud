import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
plt.rcParams["text.parse_math"] = False
D = json.load(open("/workspace/book/lab/gcplab/runs/ch36_enterprise.json"))
F = D["final"]

# Fig 1: gets / controls / escapes
fig, ax = canvas(10.5, 5.2, 10.5, 6.2)
cols = [("What the business gets", TEAL, ["Permission-aware search across\nDrive, Calendar and people", "An assistant that answers from\nthe bank's own documents", "Agents staff build themselves\n(Workflow Builder)", "Google-made agents\n(Deep Research and others)", "Registered engineering agents\n(ADK, A2A) in one gallery"]),
        ("What IT controls", IND, ["App location, licenses, IAM\non apps and data stores", "Connectors, filters, org policies\non sources and egress", "Feature toggles: building,\nsharing, approval, models", "Model Armor templates,\nperimeter, access levels", "Audit logs, observability,\nownership transfer"]),
        ("What escapes both", CORAL, ["Oversharing at the source,\nfaithfully honored", "Knowledge files in a shared\nagent, readable by all its users", "Stale ACLs between\nidentity syncs (ingested)", "Controls missing in the\nchosen region", "Answers copied out of\nthe app by the user"])]
for i, (t, c, items) in enumerate(cols):
    x = 0.25 + i * 3.45
    box(ax, x, 5.2, 3.2, 0.7, t, c, fs=9.5, bold=True, fill=0.25)
    for j, it in enumerate(items):
        box(ax, x, 4.25 - j * 0.98, 3.2, 0.8, it, c, fs=8)
save(fig, "ch36-fig01-gets-controls-escapes")

# Fig 2: Signature 18, five gates
fig, ax = canvas(11, 5.6, 11, 6.6)
gates = [("1 Source ACL", "Drive sharing, groups,\nlabels (owned by the\ndocument's owner)", "oversharing is honored;\nfolder-level changes"),
         ("2 Connector scope", "include filters on\nshared drives; allowed\ndata sources policy", "deny-lists miss new\ndrives; ingested ACLs\nlag identity sync"),
         ("3 App access", "license, IAM on the app,\nperimeter, access level", "a licensed user in the\nright place passes"),
         ("4 Agent sharing", "owner shares; admin\napproval if turned on", "knowledge files bypass\ngate 1 for every user\nof the agent"),
         ("5 Answer screening", "Model Armor prompt and\nresponse templates", "custom ADK, A2A agents\nnot screened; fail-open\nmode; region gaps")]
for i, (g, ctl, leak) in enumerate(gates):
    x = 0.2 + i * 2.17
    box(ax, x, 4.3, 1.95, 0.8, g, IND, fs=9, bold=True, fill=0.25)
    box(ax, x, 2.6, 1.95, 1.4, ctl, TEAL, fs=7.6)
    box(ax, x, 0.55, 1.95, 1.6, leak, CORAL, fs=7.6)
    if i < 4:
        arrow(ax, x + 1.95, 4.7, x + 2.17, 4.7)
ax.text(0.2, 6.25, "Signature 18. Five gates between a document and an answer, and where each one leaks", fontsize=10.5, fontweight="bold")
ax.text(0.2, 5.7, "document", fontsize=8.5, color=G1); ax.text(10.4, 5.7, "answer", fontsize=8.5, color=G1)
ax.text(0.2, 2.25, "what leaks", fontsize=8, color=CORAL)
save(fig, "ch36-fig02-signature-five-gates")

# Fig 3: control register for the UK app
fig, ax = plt.subplots(figsize=(10.5, 6.4)); ax.axis("off")
rows = D["controls"]
def col(s):
    s = s.lower()
    if s.startswith("not") or "global only" in s: return CORAL
    if "verify" in s: return LAV
    if "off" in s and "enable" in s or s.startswith("off unless"): return SKY
    return TEAL
for i, r in enumerate(rows):
    y = 1 - (i + 1) / (len(rows) + 1)
    ax.add_patch(plt.Rectangle((0, y - 0.018), 0.02, 0.036, color=col(r["uk_status"]), transform=ax.transAxes))
    ax.text(0.03, y, f"{r['id']}  {r['control']}", fontsize=7.6, va="center", transform=ax.transAxes)
    ax.text(0.66, y, r["uk_status"], fontsize=7.4, va="center", transform=ax.transAxes, color=CH)
ax.set_title("The control register for a Gemini Enterprise app in europe-west2, from Google's documentation (read 21 Nov 2026)", fontsize=9, loc="left")
ax.text(0.0, -0.02, "green available; blue available but off until enabled; lavender VERIFY; coral not available in this location", fontsize=7.5, transform=ax.transAxes, color=G1)
save(fig, "ch36-fig04-control-register")

# Fig 4: permission debt
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
deb = {}
for x in D["permission_debt"]: deb[x["doc"].split("/")[0]] = deb.get(x["doc"].split("/")[0], 0) + 1
a1.barh(list(deb), list(deb.values()), color=CORAL); a1.set_title("Pre-launch scan: 10 documents wrongly shared", fontsize=9, loc="left")
for i, v in enumerate(deb.values()): a1.text(v + 0.1, i, str(v), va="center", fontsize=8)
a1.set_xlabel("documents in restricted or confidential drives reachable by pilot users")
b = D["reach_before_fix"]; a = D["reach_after_fix"]
labels = ["no filter,\nbefore fix", "allow list,\nbefore fix", "no filter,\nafter fix", "allow list,\nafter fix"]
vals = [sum(b["no_filter"].values()), sum(b["allow_list"].values()), sum(a["no_filter"].values()), sum(a["allow_list"].values())]
a2.bar(labels, vals, color=[CORAL, TEAL, IND, TEAL]); a2.set_title("Confidential or restricted documents a pilot user can reach", fontsize=9, loc="left")
for i, v in enumerate(vals): a2.text(i, v + 1, str(v), ha="center", fontsize=8)
a2.text(1.5, 40, "the 85 remaining are the team leads'\nMI pack, readable by them by design", ha="center", fontsize=7.5, color=G1)
for axx in (a1, a2):
    for sp in ("top", "right"): axx.spines[sp].set_visible(False)
save(fig, "ch36-fig05-permission-debt")

# Fig 5: injections
fig, ax = plt.subplots(figsize=(10, 3.9))
sc = D["scenarios"]; names, vals, cols_ = [], [], []
for s in sc:
    c = "+".join(x.replace("source_scan", "scan").replace("tripwire", "tripwire") for x in s["controls"]) or "no detection"
    names.append(f"{s['injection']} {s['mode'].replace('_', ' ')}\n{c}"); vals.append(s["exposures_through_app"])
    cols_.append(CORAL if s["exposures_through_app"] else TEAL)
ax.bar(range(len(vals)), vals, color=cols_); ax.set_xticks(range(len(vals))); ax.set_xticklabels(names, fontsize=6.4)
for i, v in enumerate(vals): ax.text(i, v + 0.6, str(v), ha="center", fontsize=8)
ax.set_ylabel("answers that retrieved an\novershared document (simulated)")
ax.set_title("Injected oversharing. I1: SAR folder findable by all staff; I2: all-staff added to board papers. Only the allow list keeps both at zero.", fontsize=8.6, loc="left")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch36-fig06-injections")

# Fig 6: staleness
fig, ax = plt.subplots(figsize=(8.5, 3.4))
st = D["staleness"]
xs = [f"{s['identity_sync_hours']} h" if s["identity_sync_hours"] else "federated\n(live)" for s in st]
ax.bar(xs, [s["stale_answers"] for s in st], color=[TEAL] + [IND] * (len(st) - 1))
for i, s in enumerate(st): ax.text(i, s["stale_answers"] + 0.6, str(s["stale_answers"]), ha="center", fontsize=8)
ax.set_xlabel("identity sync interval for an ingested connector"); ax.set_ylabel("answers from content the\nuser had lost access to")
ax.set_title("Twelve movers in a month: stale-ACL answers by identity sync interval (simulated)", fontsize=9, loc="left")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch36-fig07-staleness")

# Fig 7: agents audit
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw={"width_ratios": [1.2, 1]})
fd = D["audits"]["google_default"]["findings"]
rules = [k for k in fd if not k.startswith("R6")]
SHORT = {"R1": "R1 sensitive knowledge, shared", "R2": "R2 shared with 50+", "R3": "R3 write action (email, ticket)", "R4": "R4 scheduled, owner left"}
a1.barh([SHORT[r[:2]] for r in rules], [fd[r] for r in rules], color=CORAL)
for i, r in enumerate(rules): a1.text(fd[r] + 0.2, i, str(fd[r]), va="center", fontsize=8)
a1.set_title("52 user-built agents: findings (same under both settings)", fontsize=8.8, loc="left")
a1.text(0.0, -0.32, f"Google default (share without approval): all reach users; {D['audits']['google_default']['people_outside_file_readership']} person-agent\npairs could query a sensitive file they could not open. Halcyon (approval with checklist): 0.",
        fontsize=7.4, transform=a1.transAxes)
pc = sorted(D["audits"]["halcyon"]["purpose_counts"].items(), key=lambda x: -x[1])
a2.barh([p for p, _ in pc][::-1], [n for _, n in pc][::-1], color=[IND if n >= 3 else G1 for _, n in pc][::-1])
a2.set_title("Same purpose built many times", fontsize=8.8, loc="left")
for axx in (a1, a2):
    for sp in ("top", "right"): axx.spines[sp].set_visible(False)
    axx.tick_params(labelsize=7.4)
save(fig, "ch36-fig08-agent-audit")

# Fig 8: model routing
fig, ax = plt.subplots(figsize=(10, 3.6)); ax.axis("off")
for j, key in enumerate(["injected_no_policy", "halcyon_policy"]):
    R = D["routing"][key]; x0 = 0.02 + j * 0.5
    ax.text(x0, 0.95, "No resource-location policy (injected)" if j == 0 else "Resource-location policy: UK locations only", fontsize=9, fontweight="bold", transform=ax.transAxes)
    for i, m in enumerate(R["models"]):
        y = 0.85 - i * 0.082
        c = CORAL if m["routed_global"] else (G1 if "unavailable" in m["status"] else TEAL)
        ax.text(x0, y, m["model"], fontsize=7.8, transform=ax.transAxes)
        ax.text(x0 + 0.2, y, m["status"], fontsize=7.4, color=c, transform=ax.transAxes)
save(fig, "ch36-fig03-model-routing")

# Fig 9: scoreboard
fig, ax = plt.subplots(figsize=(10, 3.3)); ax.axis("off")
sb = [("GE-1", "Permission debt found and fixed before launch", "10 documents in 3 drives", "met"),
      ("GE-2", "Connector scoped by allow list to approved drives", "8 of 12 drives; injected SAR folder 0 answers", "met"),
      ("GE-3", "Oversharing detected at source within a day", "scan 16.3 h (I1); tripwire under 1 h (I2)", "met"),
      ("GE-4", "User-built agents audited; sharing approved", "52 agents, 9 R1 findings stopped at approval", "met"),
      ("GE-5", "Model traffic kept in the app location", "policy blocks 8 models routed to global", "met"),
      ("GE-6", "Live tenant evidence (app, connectors, logs)", "not run; simulated estate", "open"),
      ("GE-7", "Content policies and CMEK for the UK app", "not available or VERIFY in europe-west2", "open")]
for i, (a, b, c, d) in enumerate(sb):
    y = 0.9 - i * 0.13
    ax.text(0.0, y, a, fontsize=8.5, fontweight="bold"); ax.text(0.07, y, b, fontsize=8.2); ax.text(0.5, y, c, fontsize=8)
    ax.text(0.92, y, d, fontsize=8.5, color=TEAL if d == "met" else CORAL, fontweight="bold")
save(fig, "ch36-fig09-scoreboard")
print("ok")
