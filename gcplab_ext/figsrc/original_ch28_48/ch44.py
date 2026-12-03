"""Chapter 44 figures, drawn from runs/ch44_review.json (Halcyon is synthetic; every record is simulated)."""
import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
import numpy as np
plt.rcParams["text.parse_math"] = False
R = json.load(open("/workspace/book/lab/gcplab/runs/ch44_review.json"))
sys.path.insert(0, "/workspace/book/lab/gcplab")
from gcplab.review import records as REC

# Fig 1: the review timeline
fig, ax = canvas(12, 3.6, 12, 4.0)
ax.text(0.1, 3.75, "The supervisory review, as Halcyon ran it (synthetic timeline)", fontsize=10.5, fontweight="bold")
st = [("Request\nletter", "week 13", IND), ("Pack\nassembled", "10 working days", TEAL), ("Pre-submission\ncheck", "skipped, as run", CORAL),
      ("Pack sent", "12 answers", TEAL), ("Two days\non site", "walk-throughs", LAV), ("Follow-up\nquestions", "Q02 corrected;\nQ07 gap", CORAL),
      ("Findings\nletter", "one\nrecommendation", IND)]
for i, (a, b, c) in enumerate(st):
    x0 = 0.2 + i * 1.68
    box(ax, x0, 1.7, 1.45, 1.25, a, c, fs=8)
    ax.text(x0 + 0.72, 1.45, b, ha="center", va="top", fontsize=7.6)
    if i: arrow(ax, x0 - 0.23, 2.32, x0, 2.32)
ax.text(0.2, 0.25, "The FCA and PRA review separately in practice; Halcyon's visit is combined here for teaching. Timings are illustrative.", fontsize=8.3)
save(fig, "ch44-fig01-review-timeline")

# Fig 2: questions to evidence
qs = list(R["questions"].keys())
who = {"Q01": "PRA", "Q02": "PRA", "Q03": "both", "Q04": "both", "Q05": "FCA", "Q06": "FCA", "Q07": "FCA", "Q08": "FCA", "Q09": "FCA", "Q10": "PRA", "Q11": "both", "Q12": "both"}
kinds = ["ledger", "audit_log", "trace", "review_record", "run_record", "decision_record", "validation_record", "test_record"]
M = np.zeros((len(qs), len(kinds)))
for i, q in enumerate(qs):
    for s in R["corrected"]["answers"][q]["sources"]:
        M[i, kinds.index(s["kind"])] = 1
fig, ax = plt.subplots(figsize=(10.5, 5.2))
ax.imshow(M, cmap=matplotlib.colors.ListedColormap(["#f4f4f4", TEAL]), aspect="auto")
ax.set_xticks(range(len(kinds))); ax.set_xticklabels([k.replace("_", "\n") for k in kinds], fontsize=8)
ax.set_yticks(range(len(qs))); ax.set_yticklabels([f"{q} ({who[q]})" for q in qs], fontsize=8.5)
ax.set_xticks(np.arange(-.5, len(kinds)), minor=True); ax.set_yticks(np.arange(-.5, len(qs)), minor=True)
ax.grid(which="minor", color="white", lw=2); ax.tick_params(which="minor", length=0)
ax.set_title("Twelve questions and the primary records that answer them (corrected pack)", fontsize=10)
save(fig, "ch44-fig02-questions-evidence")

# Fig 3: evidence sources
fig, ax = canvas(11.5, 4.8, 11.5, 5.3)
ax.text(0.1, 5.05, "Where the evidence comes from: records the system writes as it runs, and signed decisions", fontsize=10.5, fontweight="bold")
srcs = [("Perimeter\nPolicy Denied audit logs\n(platform-written)", 3.6, CORAL), ("Gateway ledger\nevery model call: step,\nroute, model, region, status", 2.55, TEAL),
        ("Traces\nspans per case: reader,\ndrafter, approval, send", 1.5, TEAL), ("Review records\naction, reviewer, time;\nfrom week 15, what was shown", 0.45, LAV)]
for t, y, c in srcs:
    box(ax, 0.2, y, 3.3, 0.85, t, c, fs=8)
    arrow(ax, 3.5, y + 0.42, 4.6, 2.4)
box(ax, 4.6, 1.9, 2.6, 1.1, "Evidence store\nhash-chained index\n(Chapter 11)", IND, fs=8.5)
arrow(ax, 7.2, 2.45, 8.2, 2.45)
box(ax, 8.2, 1.9, 3.0, 1.1, "Evidence pack\n12 answers, each with\nits query and source hashes", IND, fs=8.5)
box(ax, 4.6, 3.6, 2.6, 0.9, "Signed decisions\nADRs, validation record,\nincident records", SKY, fs=8)
arrow(ax, 5.9, 3.6, 5.9, 3.0)
box(ax, 8.2, 3.6, 3.0, 0.9, "Slides and dashboards\nsummaries only:\nnever a source", G1, fs=8)
save(fig, "ch44-fig03-evidence-sources")

# Fig 4: slide vs ledger
led = REC.ledger()
w = REC.WEEKS
flash = [sum(int(r["calls"].get("200", 0)) for r in led if r["step"] == "S06" and r["week"] == x and r["model"] == REC.BASE) for x in w]
argon = [sum(int(r["calls"].get("200", 0)) for r in led if r["step"] == "S06" and r["week"] == x and r["model"] == REC.ARGON) for x in w]
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.bar(w, flash, color=G1, label="S06 calls on gemini-3.5-flash (ledger)")
ax.bar(w, argon, bottom=flash, color=TEAL, label="S06 calls on gemini-4-argon (ledger)")
ax.axvline(6.5, color=CORAL, ls="--"); ax.text(6.6, max(flash) * 1.05, "slide prepared (week 6):\n'no model changes'", color=CORAL, fontsize=8)
ax.set_xlabel("week of production"); ax.set_ylabel("successful S06 calls"); ax.set_xticks(w)
ax.legend(frameon=False, fontsize=8, loc="lower left"); ax.set_ylim(0, max(flash) * 1.4)
ax.set_title("The answer from the slide and the answer from the ledger (simulated)", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch44-fig04-slide-vs-ledger")

# Fig 5: the call that could not leave
e = REC.policy_denied()[1]; pp = e["protoPayload"]; md = pp["metadata"]
fig, ax = canvas(11.5, 4.6, 11.5, 5.0)
ax.text(0.1, 4.75, "The call that could not leave: one Policy Denied audit entry, annotated (field names as Google documents them; values synthetic)", fontsize=9.5, fontweight="bold")
lines = [("logName", ".../logs/cloudaudit.googleapis.com%2Fpolicy", "the Policy Denied log; it cannot be disabled"),
         ("serviceName / methodName", f"{pp['serviceName']} / GenerateContent", "a model call, from a notebook"),
         ("principalEmail", pp["authenticationInfo"]["principalEmail"], "who tried"),
         ("violationReason", md["violationReason"], "source and target in different perimeters"),
         ("egressViolations.source", md["egressViolations"][0]["source"], "inside: the customer data project"),
         ("egressViolations.targetResource", md["egressViolations"][0]["targetResource"], "outside: a data science sandbox"),
         ("vpcServiceControlsUniqueId", md["vpcServiceControlsUniqueId"], "the id a supervisor can ask you to look up"),
         ("status", "code 7, request prohibited by policy", "the call did not happen")]
for i, (k, v, n) in enumerate(lines):
    y = 4.2 - i * 0.5
    ax.text(0.2, y, k, fontsize=8.3, family="monospace", color=IND)
    ax.text(3.6, y, v, fontsize=8.3, family="monospace")
    ax.text(8.2, y, n, fontsize=8.1, color=CH)
save(fig, "ch44-fig05-call-could-not-leave")

# Fig 6: notice funnel
q = R["corrected"]["answers"]["Q07"]["answer"]
labels = ["notice cases", "agent extracted\nthe notice", "draft mentions\nthe notice", "letter mentions\nthe notice", "record shows the\nreviewer saw it"]
vals = [q["cases"], q["agent_extracted_notice"], q["draft_mentions_notice"], q["letter_mentions_notice"], q["reviewer_shown_notice_evidenced"]]
fig, ax = plt.subplots(figsize=(10, 3.9))
ax.bar(labels, vals, color=[IND, TEAL, TEAL, TEAL, CORAL])
for i, v in enumerate(vals): ax.text(i, v + 60, f"{v:,}", ha="center", fontsize=9)
ax.set_ylim(0, q["cases"] * 1.15)
ax.set_title("Q07 in weeks 1 to 13: what the records could show about the customer's notice (simulated)", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch44-fig06-notice-evidence")

# Fig 7: before and after the control
b = R["corrected"]["answers"]["Q07"]["answer"]; a = R["after_control"]["q07"]
fig, axs = plt.subplots(1, 2, figsize=(10, 3.6))
axs[0].bar(["weeks 1-13", "weeks 15-18"], [1000 * b["letters_sent_without_notice"] / b["cases"], 1000 * a["letters_sent_without_notice"] / a["cases"]], color=[CORAL, TEAL])
axs[0].set_title("Letters sent without the notice, per 1,000 cases", fontsize=9)
axs[1].bar(["weeks 1-13", "weeks 15-18"], [100 * b["reviewer_shown_notice_evidenced"] / b["cases"], 100 * a["reviewer_shown_notice_evidenced"] / a["cases"]], color=[CORAL, TEAL])
axs[1].set_title("Cases with a record that the reviewer saw the notice (%)", fontsize=9); axs[1].set_ylim(0, 105)
for ax_ in axs:
    for s in ("top", "right"): ax_.spines[s].set_visible(False)
fig.suptitle("The new control: show the notice, record that it was shown, return drafts that omit it (simulated)", fontsize=10)
save(fig, "ch44-fig07-control-before-after")

# Fig 8: outcomes by group
o = R["corrected"]["answers"]["Q09"]["answer"]
ks = list(o.keys())
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.barh(range(len(ks)), [o[k]["rate_pct"] for k in ks], color=[TEAL, CORAL, LAV, G1])
ax.set_yticks(range(len(ks))); ax.set_yticklabels(ks, fontsize=8.5); ax.invert_yaxis()
for i, k in enumerate(ks): ax.text(o[k]["rate_pct"] + 0.1, i, f"{o[k]['complaints']} of {o[k]['cases']:,}", va="center", fontsize=8.5)
ax.set_xlabel("complaints within 30 days (%)")
ax.set_title("Q09: complaint rates by group, weeks 1 to 13 (simulated). Small groups carry wide uncertainty.", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "ch44-fig08-outcomes-by-group")
print("ok")
