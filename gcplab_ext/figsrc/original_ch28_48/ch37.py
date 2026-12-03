import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
plt.rcParams["text.parse_math"] = False
D = json.load(open("/workspace/book/lab/gcplab/runs/ch37_workspace.json"))
F = D["final"]; SC = D["scenarios"]
pick = lambda g, d: next(s for s in SC if s["regime"] == g and s["detection"] == d)

# Fig 1: where Workspace agents act, and the control at each surface
fig, ax = canvas(11, 5.6, 11, 6.6)
rows = [("Gemini side panel and\nAsk Gemini in Chat, Drive", "drafts, creates Docs, Sheets,\nSlides; sends email; schedules", "preview card to confirm before\nexternal email or scheduling;\nDLP for Gemini on sources"),
        ("Workspace Studio flows", "run unattended on a starter:\nreply, send, forward, post,\nedit, copy, move, webhook", "collaboration steps; external\napproval; DLP for Studio; logs;\nstop by OU move or support"),
        ("Third-party MCP connectors\nin the side panel", "read and act in Salesforce,\nHubSpot, Asana and others", "on by default; Marketplace\nallowlist decides which apps"),
        ("Gemini Enterprise actions\n(Chapter 36)", "send, reply, forward from\nthe assistant via connector", "Gmail data store in global,\nus, eu only: not in a UK app")]
heads = ["Surface", "What it can do", "Where the control sits"]
for j, h in enumerate(heads):
    box(ax, 0.2 + j * 3.6, 5.6, 3.4, 0.6, h, IND, fs=9.5, bold=True, fill=0.25)
for i, r in enumerate(rows):
    for j, t in enumerate(r):
        box(ax, 0.2 + j * 3.6, 4.4 - i * 1.3, 3.4, 1.1, t, [TEAL, SKY, CORAL][j] if not (i == 3 and j == 2) else CORAL, fs=8)
save(fig, "ch37-fig01-surfaces")

# Fig 2: the action ladder
fig, ax = canvas(11, 5.2, 11, 6.2)
rungs = [("Read", "summarize, search, decide", "DLP for Gemini blocks labeled sources", TEAL),
         ("Write to self", "notify me, draft, label,\nedit own unshared files", "allowed in creator-only mode", TEAL),
         ("Write to colleagues", "post in Chat, send internal\nemail, edit shared files", "collaboration steps setting;\nnamed group only at Halcyon", SKY),
         ("Write outside", "reply, send or forward to\nclients; copy to shared folders", "external approval; DLP for Studio;\noutbound Gmail DLP; at Halcyon: draft only", CORAL),
         ("Act on other systems", "webhooks, third-party\nconnectors, custom steps", "off at Halcyon; Marketplace\nallowlist; approval if enabled", LAV)]
for i, (r, what, ctl, c) in enumerate(rungs):
    y = 0.4 + i * 1.1; x = 0.2 + i * 0.25
    box(ax, x, y, 2.2, 0.85, r, c, fs=9.5, bold=True, fill=0.3)
    box(ax, x + 2.4, y, 3.2, 0.85, what, c, fs=8)
    box(ax, x + 5.8, y, 3.85, 0.85, ctl, c, fs=8)
ax.text(0.3, 6.0, "The action ladder: each rung up reaches more people and needs a stronger control", fontsize=10.5, fontweight="bold")
save(fig, "ch37-fig02-action-ladder")

# Fig 3: control register
fig, ax = plt.subplots(figsize=(11, 6.0)); ax.axis("off")
def col(s):
    s = s.lower()
    if s.startswith("gap"): return CORAL
    if "verify" in s or "edition" in s: return LAV
    if "configure" in s: return SKY
    return TEAL
for i, r in enumerate(D["register"]):
    y = 1 - (i + 1) / (len(D["register"]) + 1)
    ax.add_patch(plt.Rectangle((0, y - 0.02), 0.015, 0.04, color=col(r["status"]), transform=ax.transAxes))
    ax.text(0.025, y, f"{r['id']}  {r['control']}", fontsize=7.4, va="center", transform=ax.transAxes)
    ax.text(0.80, y, r["status"], fontsize=7.0, va="center", transform=ax.transAxes)
ax.set_title("The Workspace control register for Gemini and Workspace Studio, from Google's documentation (read 21 Nov 2026)", fontsize=9, loc="left")
ax.text(0.0, -0.03, "green default or contract; blue configure; lavender edition-dependent or VERIFY; coral gap for a UK bank", fontsize=7.5, transform=ax.transAxes, color=G1)
save(fig, "ch37-fig03-register")

# Fig 4: injected failure timeline
fig, ax = plt.subplots(figsize=(10.5, 3.9))
base = pick("pilot_exception", "none")
lanes = [("no detection", "none"), ("customer complaint", "complaint"), ("weekly flow audit", "weekly_audit"), ("daily log join", "daily_correlation")]
for i, (lab, d) in enumerate(lanes):
    s = pick("pilot_exception", d); y = len(lanes) - i
    end = s["stopped_after_hours"] or 500
    ax.plot([0, end], [y, y], color=G1, lw=6, solid_capstyle="butt")
    for t in base["leak_times_hours_after_start"]:
        ax.scatter(t, y, marker="x", color=CORAL if t < end else G1, s=60, zorder=3)
    if s["stopped_after_hours"]:
        ax.scatter(end, y, marker="|", color=IND, s=300, zorder=3)
    ax.text(-8, y, f"{lab}", ha="right", va="center", fontsize=8.5)
    ax.text(505, y, (f"{s['leaks_reaching_clients']} wrong replies sent" if s['leaks_reaching_clients'] != 1 else "1 wrong reply sent"), va="center", fontsize=8.5)
ax.set_xlim(-150, 600); ax.set_ylim(0.3, len(lanes) + 0.7); ax.set_yticks([])
ax.set_xlabel("hours after the flow was turned on (day 9, 09:00); x = a reply carrying another client's details; | = flow stopped")
ax.set_title("The email that should not have been sent: an unattended reply flow, and four ways of finding it", fontsize=9.5, loc="left")
for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
save(fig, "ch37-fig06-injected-failure")

# Fig 5: regimes
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.8))
regs = [("pilot exception\n(no approval)", "pilot_exception"), ("Google default\n(approve each)", "google_default"), ("DLP block\n(labels)", "dlp_block"), ("Halcyon\n(draft + DLP)", "halcyon")]
lk = [pick(g, "none")["leaks_reaching_clients"] for _, g in regs]
ex = [F["expected_leaks_no_detection"][g] for _, g in regs]
mn = [pick(g, "none")["human_minutes"] / 60 for _, g in regs]
x = range(len(regs))
a1.bar([i - 0.2 for i in x], lk, 0.4, color=CORAL, label="seeded run"); a1.bar([i + 0.2 for i in x], ex, 0.4, color=LAV, label="expected")
a1.set_xticks(list(x)); a1.set_xticklabels([r for r, _ in regs], fontsize=7.5); a1.set_title("Replies carrying another client's details that reached clients (month)", fontsize=8.5); a1.legend(fontsize=7.5)
a2.bar(list(x), mn, color=IND); a2.axhline(378 * 6 / 60, color=G1, ls="--"); a2.text(3.4, 378 * 6 / 60 + 0.8, "all by hand", fontsize=7.5, ha="right", color=G1)
a2.set_xticks(list(x)); a2.set_xticklabels([r for r, _ in regs], fontsize=7.5); a2.set_title("Hours of a person's time (assumed minutes per item)", fontsize=8.5)
save(fig, "ch37-fig07-regimes")

# Fig 6: approval fatigue assumption
import math
fig, ax = plt.subplots(figsize=(8, 3.8))
n = list(range(0, 61))
ax.plot(n, [0.92 * math.exp(-max(0, k - 10) / 25) for k in n], color=IND, lw=2)
ax.scatter([18], [D["assumptions"]["p_catch_approval_at_18_per_day"]], color=CORAL, zorder=3)
ax.annotate(f"F72's owner: 18 approvals a day, {D['assumptions']['p_catch_approval_at_18_per_day']:.2f}", (18, D["assumptions"]["p_catch_approval_at_18_per_day"]), (24, 0.75), fontsize=8, arrowprops=dict(arrowstyle="-", color=G1))
ax.axhline(D["assumptions"]["p_catch_draft"], color=TEAL, ls="--"); ax.text(60, D["assumptions"]["p_catch_draft"] + 0.02, "reading a full draft before sending (assumed 0.92)", fontsize=8, ha="right", color=TEAL)
ax.set_xlabel("approvals asked of one person per day"); ax.set_ylabel("chance a wrong reply is caught"); ax.set_ylim(0, 1)
ax.set_title("Illustrative: the approval-fatigue assumption the lab uses (in the style of Chapter 18's reviewer profiles, not measured)", fontsize=8.5, loc="left")
save(fig, "ch37-fig04-approval-fatigue")

# Fig 7: audit of 72 flows
A = D["audits"]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.9), gridspec_kw={"width_ratios": [1.3, 1]})
k = list(A["google_default"]["findings"].keys()); v = [A["google_default"]["findings"][x] for x in k]
a1.barh(range(len(k)), v, color=CORAL); a1.set_yticks(range(len(k))); SH = {"A1": "A1 sends outside the bank", "A2": "A2 AI text sent to others", "A3": "A3 email starter + send", "A4": "A4 confidential source to others", "A5": "A5 webhook out", "A6": "A6 owner has left"}
a1.set_yticklabels([SH[x[:2]] for x in k], fontsize=8); a1.invert_yaxis()
for i, val in enumerate(v): a1.text(val + 0.5, i, str(val), va="center", fontsize=8)
a1.set_title("Audit findings over 72 flows (same under every setting)", fontsize=8.5)
cats = ["runs unattended", "runs with user approval", "drafts for a person to send", "blocked at run"]
regs2 = [("Google default", "google_default"), ("pilot exception", "pilot_exception"), ("Halcyon", "halcyon")]
left = [0] * 3
for c, colr in zip(cats, [G1, SKY, TEAL, CORAL]):
    vals = [A[g]["outcome"].get(c, 0) for _, g in regs2]
    a2.barh(range(3), vals, left=left, color=colr, label=c); left = [a + b for a, b in zip(left, vals)]
a2.set_yticks(range(3)); a2.set_yticklabels([r for r, _ in regs2], fontsize=8); a2.invert_yaxis(); a2.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
a2.set_title("What each setting does with the same flows", fontsize=8.5)
save(fig, "ch37-fig05-flow-audit")

# Fig 8: scoreboard
rows = [("WS-1", "Workspace control register written; UK gap recorded", "16 rows; data regions EU, exception owned", "met"),
        ("WS-2", "No flow sends outside the bank unattended", f"{len(F['external_unattended_pilot_exception'])} under the pilot exception; {len(F['external_unattended_halcyon'])} under Halcyon", "met"),
        ("WS-3", "Injected unattended sender found within a day", "daily log join: 22.0 h, 0 replies with other clients' details", "met"),
        ("WS-4", "External replies seen by a person before sending", f"{pick('halcyon','none')['drafts_for_person']} drafts; {pick('halcyon','none')['caught_by_person']} caught", "met"),
        ("WS-5", "One permission revoked: payments ops approval exception", "Never -> Always; collaboration steps restricted", "met"),
        ("WS-6", "Live tenant evidence (Admin console, logs, DLP on API-sent mail)", "not run; flows and logs simulated", "open"),
        ("WS-7", "UK data region for Workspace and Gemini", "not offered (US, Europe, No preference)", "open")]
fig, ax = plt.subplots(figsize=(11, 3.9)); ax.axis("off")
for i, r in enumerate(rows):
    y = 1 - (i + 1) / (len(rows) + 1); c = TEAL if r[3] == "met" else CORAL
    ax.add_patch(plt.Rectangle((0, y - 0.04), 0.012, 0.08, color=c, transform=ax.transAxes))
    ax.text(0.02, y, r[0], fontsize=8.5, va="center", fontweight="bold", transform=ax.transAxes)
    ax.text(0.08, y, r[1], fontsize=8, va="center", transform=ax.transAxes)
    ax.text(0.55, y, r[2], fontsize=8, va="center", transform=ax.transAxes)
    ax.text(0.95, y, r[3], fontsize=8.5, va="center", color=c, transform=ax.transAxes)
ax.set_title("Chapter 37 scoreboard (simulated)", fontsize=9.5, loc="left")
save(fig, "ch37-fig08-scoreboard")
print("ok")
