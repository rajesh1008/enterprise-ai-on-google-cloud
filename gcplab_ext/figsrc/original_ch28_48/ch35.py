import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
plt.rcParams["text.parse_math"] = False
D = json.load(open("/workspace/book/lab/gcplab/runs/ch35_validation.json"))
S = json.load(open("/workspace/book/lab/gcplab/runs/ch31_shadow.json"))["exit_by_week"][4]["strata"]

# Fig 1: what validators need, SS1/23 principles to evidence
fig, ax = canvas(10.5, 4.6, 10.5, 5.6)
pr = [("P1 Identification\nand tiering", "inventory entry, tier,\nsystem boundary (Ch35)"), ("P2 Governance", "owners, SMF, risk appetite,\nADRs and signers"),
      ("P3 Development,\nimplementation, use", "design (Ch13), evaluation\n(Ch30), shadow (Ch31)"), ("P4 Independent\nvalidation", "evidence pack, replay\n(Ch32), mock validation"),
      ("P5 Risk mitigants", "human review scope,\nmonitoring, release gate (Ch34)")]
for i, (p, e) in enumerate(pr):
    x = 0.2 + i * 2.06
    box(ax, x, 3.2, 1.9, 1.3, p, IND, fs=8, bold=True); box(ax, x, 1.2, 1.9, 1.5, e, TEAL, fs=7.5)
    arrow(ax, x + 0.95, 3.2, x + 0.95, 2.7)
ax.text(0.2, 5.1, "PRA SS1/23's five principles and the evidence Halcyon's KYC agents bring to each", fontsize=9.5)
ax.text(0.2, 0.5, "SR 26-2 (US, April 2026) places generative and agentic AI outside its scope; governance still applies.", fontsize=8.5, color=G1)
save(fig, "ch35-fig01-what-validators-need")

# Fig 2: the system boundary
fig, ax = canvas(10, 5, 10, 6)
zone(ax, 0.3, 0.6, 6.6, 4.9, "Validated system: KYC refresh agents (9 components)", IND)
comps = ["S02 classifier", "S03 notes reader", "S06 document reader", "S12 drafting", "Supervisor", "Rules D1-D5, router", "Policy index", "Gateway", "Evaluation harness"]
for i, c in enumerate(comps):
    r, k = divmod(i, 3); box(ax, 0.6 + k * 2.1, 3.9 - r * 1.3, 1.9, 0.9, c, TEAL if i < 5 else LAV, fs=7.5)
zone(ax, 7.2, 0.6, 2.6, 4.9, "Outside, relied on", CORAL)
for i, c in enumerate(["Gemini models\n(Google)", "Exit route model\n(Ch29)", "Case system", "Human reviewers"]):
    box(ax, 7.4, 4.2 - i * 1.05, 2.2, 0.85, c, CORAL if i < 2 else G1, fs=7.5)
save(fig, "ch35-fig02-boundary")

# Fig 3: priced thresholds
fig, ax = plt.subplots(figsize=(9, 4.2))
th = [t for t in D["thresholds"] if t["price"]["expected_errors_month"] is not None]
left = 0
for t, c in zip(th, [CORAL, IND, LAV, SKY]):
    short = {"T1": "severe errors, bound 1%", "T2": "accuracy margin 2 points", "T3": "judge sensitivity 0.85", "T5": "supervisor catch rate 70%"}
    v = t["price"]["gbp_month"]; ax.barh(0, v, left=left, color=c, label=f"{t['id']} GBP {v:,.0f}: {short[t['id']]}"); left += v
ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=2, frameon=False)
ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=2, frameon=False)
ax.axvline(D["appetite_gbp_month"], color=CH, ls="--"); ax.text(D["appetite_gbp_month"] - 150, -0.55, f"appetite GBP {D['appetite_gbp_month']:,}/month", ha="right", fontsize=8.5)
ax.set_yticks([]); ax.set_xlim(0, 17500); ax.set_ylim(-0.8, 1.0); ax.set_xlabel("expected cost of errors per month if every threshold sits at its limit (GBP, illustrative unit costs)")
ax.set_title(f"Every threshold priced at its limit: GBP {D['final']['thresholds_price_gbp_month']:,.0f} a month, within appetite. T1 is 91% of the total.", fontsize=9, loc="left")
for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
save(fig, "ch35-fig03-priced-thresholds")

# Fig 4: injected unpriced threshold
fig, ax = canvas(10, 3.4, 10, 4)
box(ax, 0.3, 1.5, 2.4, 1.3, "T5: supervisor\ncatch rate >= 70%\nowner: none\nprice: none", CORAL, fs=8)
box(ax, 3.3, 1.5, 2.6, 1.3, "Validator check C04:\nevery threshold has\nan owner and a price", LAV, fs=8)
box(ax, 6.5, 2.3, 3.2, 0.9, "Injected: NOT APPROVED\n(blocking F-UNPRICED)", CORAL, fs=8)
box(ax, 6.5, 0.9, 3.2, 0.9, "Priced: 6.8 drafts a month\nreach reviewers, GBP 203", TEAL, fs=8)
arrow(ax, 2.7, 2.15, 3.3, 2.15); arrow(ax, 5.9, 2.4, 6.5, 2.7); arrow(ax, 5.9, 1.9, 6.5, 1.35)
save(fig, "ch35-fig04-unpriced")

# Fig 5: shadow evidence per stratum
fig, ax = plt.subplots(figsize=(9, 3.6))
names = list(S)
for i, s in enumerate(names):
    v = S[s]; ub = v["severe_upper_95"]
    ax.barh(i, ub * 100, color=TEAL if v["decision"] == "eligible" else G1)
    ax.text(min(ub * 100, 6) + 0.1, i, f"{v['severe']}/{v['n']} severe, upper bound {ub:.2%}  {v['decision']}", va="center", fontsize=8)
ax.axvline(1.0, color=CORAL, ls="--"); ax.text(1.05, len(names) - 0.4, "1% limit (T1)", color=CORAL, fontsize=8)
ax.set_yticks(range(len(names))); ax.set_yticklabels([n.replace("_", " ") for n in names]); ax.set_xlim(0, 10)
ax.set_xlabel("severe error rate, exact upper 95% bound (%), week 5 of shadow (Chapter 31, simulated); PEP bar truncated")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch35-fig05-shadow-strata")

# Fig 6: monitoring as a condition
fig, ax = canvas(10.5, 4.2, 10.5, 5)
rows = [("Severe-route mismatch alarm", "any match", "Priya Raman", "case review in 1 day"),
        ("Adjudication sample, severe bound", "> 1% per stratum", "Daniel Hughes", "suspend straight-through"),
        ("Decision mix per prompt version", "outside band", "Daniel Hughes", "investigate, revalidate"),
        ("Cost per case, 90th percentile", "> $0.075", "Sarah Lindell", "decomposition review"),
        ("Model version change", "any", "Daniel Hughes", "full evaluation and shadow")]
for j, h in enumerate(["Metric", "Trigger", "Owner", "Action"]): ax.text([0.2, 4.0, 6.0, 8.0][j], 4.5, h, fontsize=9, fontweight="bold")
for i, r in enumerate(rows):
    for j, c in enumerate(r): ax.text([0.2, 4.0, 6.0, 8.0][j], 3.8 - i * 0.75, c, fontsize=8.5)
save(fig, "ch35-fig06-monitoring")

# Fig 7: evidence pack manifest
fig, ax = canvas(10, 3.8, 10, 4.6)
for j, h in enumerate(["Evidence", "Run record", "SHA-256 (16)", "Simulated"]): ax.text([0.2, 2.4, 5.6, 8.4][j], 4.1, h, fontsize=9, fontweight="bold")
for i, m in enumerate(D["manifest"]):
    y = 3.5 - i * 0.55
    for j, c in enumerate([m["source"], m["file"], m["sha256_16"], "yes" if m["simulated"] else "no"]):
        ax.text([0.2, 2.4, 5.6, 8.4][j], y, c, fontsize=8.5, family="monospace" if j == 2 else None, color=CORAL if (j == 3 and m["simulated"]) else CH)
save(fig, "ch35-fig07-manifest")

# Fig 8: the validator's finding
fig, ax = canvas(10.5, 4.4, 10.5, 5.4)
F = D["final"]["checks"]
for i, (k, ok) in enumerate(F.items()):
    r, c = divmod(i, 6); box(ax, 0.3 + c * 1.7, 3.6 - r * 1.2, 1.5, 0.9, k, TEAL if ok else CORAL, fs=9, bold=True)
ax.text(0.3, 4.9, f"Decision: {D['final']['decision']} ({D['final']['conditions']} conditions)", fontsize=10, fontweight="bold")
ax.text(0.3, 1.2, "Condition 1 (F-SCOPE): straight-through limited to standard retail; all other strata stay with human review.", fontsize=8.5)
ax.text(0.3, 0.6, "Condition 2 (F-LIVE, C12): repeat outcome testing and shadow on the production model within 90 days.", fontsize=8.5)
save(fig, "ch35-fig08-finding")

# Fig 9: scoreboard
items = [("MR-1", "Evidence pack assembled and hashed", "6 run records, 9 components", "met"),
         ("MR-2", "Every threshold owned and priced", "5 of 5; GBP 14,903 vs 16,000", "met"),
         ("MR-3", "Unpriced threshold blocked", "T5 blocked, then priced", "met"),
         ("MR-4", "Validation decision", "approved, 2 conditions", "met"),
         ("MR-5", "Live-model evidence (condition 2)", "due within 90 days", "open"),
         ("MR-6", "Thin strata evidenced", "outside scope; human review", "open")]
fig, ax = canvas(10, 4.4, 10, 6.6)
for i, (k, d, r, s) in enumerate(items):
    y = 5.9 - i * 1.0
    ax.text(0.2, y, k, fontsize=9.5, fontweight="bold", color=CH); ax.text(1.0, y, d, fontsize=9, color=CH)
    ax.text(5.6, y, r, fontsize=8.5, color=CH); ax.text(9.4, y, s, fontsize=9.5, color=TEAL if s == "met" else CORAL, fontweight="bold")
save(fig, "ch35-fig09-scoreboard")
