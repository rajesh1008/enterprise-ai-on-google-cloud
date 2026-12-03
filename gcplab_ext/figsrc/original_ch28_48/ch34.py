import json, sys
sys.path.insert(0, "/workspace/book/figsrc")
from common import *
plt.rcParams["text.parse_math"] = False
D = json.load(open("/workspace/book/lab/gcplab/runs/ch34_delivery.json"))

# Fig 1: the pipeline
fig, ax = canvas(11, 3.6, 11, 4)
st = [("Build\nhermetic, digest,\nSBOM", IND), ("Unit and\ncontract tests", IND), ("Policy checks\nTerraform plan,\nmodel allowlist", LAV),
      ("Evaluation gate\nChapter 30,\nper stratum", CORAL), ("Approval\ntwo-person for\nhigh risk", LAV), ("Staging\nreplay sample", SKY),
      ("Canary\n10% then 50%", TEAL), ("Full\nrollout", TEAL)]
for i, (t, c) in enumerate(st):
    x = 0.15 + i * 1.35; box(ax, x, 1.4, 1.2, 1.5, t, c, fs=7.5)
    if i < len(st) - 1: arrow(ax, x + 1.2, 2.15, x + 1.35, 2.15)
ax.text(0.15, 3.5, "Every change to the KYC flow: code, prompt, model version, tool schema, configuration, infrastructure", fontsize=9)
ax.text(0.15, 0.7, "Attestation signed by the pipeline's service account at the end; only attested digests are admitted to production", fontsize=8.5, color=G1)
save(fig, "ch34-fig03-pipeline")

# Fig 2: sidebar, the laptop path
fig, ax = canvas(10, 4.2, 10, 5)
box(ax, 0.3, 3.2, 1.8, 1.0, "Commit", IND); box(ax, 2.6, 3.2, 2.2, 1.0, "Pipeline\n(all gates)", IND)
box(ax, 5.3, 3.2, 1.9, 1.0, "Attested\ndigest", TEAL); box(ax, 7.7, 2.0, 2.0, 1.4, "Production\nadmission\ncheck", CORAL)
box(ax, 0.3, 0.8, 1.8, 1.0, "Laptop,\nold checkout", G1); box(ax, 2.6, 0.8, 2.2, 1.0, "docker build,\ngcloud deploy", G1)
arrow(ax, 2.1, 3.7, 2.6, 3.7); arrow(ax, 4.8, 3.7, 5.3, 3.7); arrow(ax, 7.2, 3.7, 7.9, 3.2, text="admitted", off=(0.3, 0.1))
arrow(ax, 2.1, 1.3, 2.6, 1.3); arrow(ax, 4.8, 1.3, 7.9, 2.2, color=CORAL, text="refused: no attestation", off=(0, -0.45))
ax.text(0.3, 0.25, f"Lab: without the policy the laptop image is admitted; with it, refused. Drift check finds {', '.join(D['bypass']['drift_detected'])}.", fontsize=8.5)
save(fig, "ch34-fig01-laptop-path")

# Fig 3: what counts as a change
fig, ax = plt.subplots(figsize=(8, 3.2))
bt = D["by_type"]
ax.barh(list(bt)[::-1], list(bt.values())[::-1], color=[TEAL, SKY, LAV, CORAL, IND, G1][::-1])
for i, v in enumerate(list(bt.values())[::-1]): ax.text(v + 0.2, i, str(v), va="center", fontsize=8.5)
ax.set_title("A simulated quarter: 40 changes to the KYC flow, by type. Prompts are the most frequent.", fontsize=9, loc="left")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch34-fig02-change-types")

# Fig 4: where the defects stopped
stages = ["unit_and_contract_tests", "policy_checks", "evaluation_gate", "canary", "full"]
lab = {"unit_and_contract_tests": "tests", "policy_checks": "policy", "evaluation_gate": "evaluation", "canary": "canary", "full": "shipped"}
dd = [(r["id"], r["defect"], r["stopped_at"]) for r in D["results"] if r["defect"]]
fig, ax = plt.subplots(figsize=(9, 3.6))
for j, s in enumerate(stages):
    items = [f"{i} {d.replace('_', ' ')}" for i, d, st in dd if st == s]
    ax.bar(j, len(items), color=CORAL if s == "full" else TEAL, width=0.6)
    for k, it in enumerate(items): ax.text(j, len(items) + 0.15 + k * 0.35, it, ha="center", fontsize=7.5)
ax.set_xticks(range(len(stages))); ax.set_xticklabels([lab[s] for s in stages]); ax.set_ylim(0, 3.5); ax.set_yticks([0, 1, 2])
ax.set_title("Seven seeded defects: six stopped by a gate, one shipped (a rare severe-route error)", fontsize=9, loc="left")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch34-fig04-defects-by-stage")

# Fig 5: environments
fig, ax = canvas(10, 4.2, 10, 5)
for i, (n, c, t) in enumerate([("dev", SKY, "synthetic data only\nengineers deploy freely"), ("staging", LAV, "synthetic and replayed\ncapsules, pipeline only"), ("prod", CORAL, "customer data, perimeter,\npipeline only, admission")]):
    zone(ax, 0.3 + i * 3.25, 1.0, 3.0, 3.4, f"halcyon-kyc-{n}", c)
    ax.text(1.8 + i * 3.25, 2.9, t, ha="center", fontsize=8.5)
    box(ax, 0.8 + i * 3.25, 1.3, 2.0, 0.8, "same Terraform\nmodule, own state", G1, fs=7.5)
ax.text(0.3, 0.4, "One module, three variable files, three state buckets. Promotion moves a digest, never a rebuild.", fontsize=8.5)
save(fig, "ch34-fig05-environments")

# Fig 6: canary days
C = D["canary"]
fig, ax = plt.subplots(figsize=(9, 3.4))
rows = [("timeouts 0.5% to 4%, counted per request, 10% canary", C["timeout_under_load_per_request"]["days"], TEAL),
        ("timeouts 0.5% to 4%, counted per case, 10% canary", C["timeout_under_load_per_case"]["days"], SKY),
        ("severe route 0.2% to 0.6%, 100% of traffic", C["rare_severe_route_100pct"]["days"], LAV),
        ("severe route 0.2% to 0.6%, 50% canary", C["rare_severe_route_50pct"]["days"], CORAL),
        ("severe route 0.2% to 0.6%, 10% canary", C["rare_severe_route_10pct"]["days"], CORAL)]
for i, (l, d, c) in enumerate(rows):
    ax.barh(i, d, color=c); ax.text(d * 1.08, i, f"{d} working days", va="center", fontsize=8)
ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows], fontsize=8); ax.set_xscale("log"); ax.set_xlim(0.8, 600)
ax.set_xlabel("working days for 80% power, one-sided exact test (80 cases a day)")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
save(fig, "ch34-fig06-canary-days")

# Fig 7: progressive rollout and rollback
fig, ax = canvas(10, 3.8, 10, 4.5)
steps = [("10%\n1 day", TEAL), ("50%\n2 days", TEAL), ("100%", TEAL)]
for i, (t, c) in enumerate(steps):
    box(ax, 0.5 + i * 2.6, 2.7, 1.8, 1.1, t, c)
    if i < 2: arrow(ax, 2.3 + i * 2.6, 3.25, 3.1 + i * 2.6, 3.25, text="metrics hold")
box(ax, 8.2, 2.4, 1.6, 1.1, "Roll back\nautomatically", CORAL)
cc = D["cost_canary"]
ax.text(0.5, 1.6, "Metrics: request error rate, latency p90, cost per case (gateway), severe-route alarm, orphan roots", fontsize=8.5)
ax.text(0.5, 1.0, f"CH-038 (model version): canary cost per case ${cc['canary_mean']:.4f} vs ${cc['baseline_mean']:.4f} on {cc['canary_cases_day1']} cases, ratio {cc['ratio']}: rolled back day 1", fontsize=8.5, color=CORAL)
arrow(ax, 1.4, 2.4, 8.2, 2.5, color=CORAL, ls="--", text="any metric breaks", off=(0, -0.35))
save(fig, "ch34-fig07-rollout")

# Fig 8: scoreboard
items = [("DL-1", "Changes shipped through the pipeline", "34 of 34 shipped; 34 ledger entries", "met"),
         ("DL-2", "Bypass refused at admission", "laptop image refused; drift found", "met"),
         ("DL-3", "Defects stopped before full rollout", "6 of 7 (rare severe route shipped)", "met"),
         ("DL-4", "High-risk changes with two-person approval", "18 of 18", "met"),
         ("DL-5", "Pipeline run on Cloud Build and Cloud Deploy", "not run: no project", "open"),
         ("DL-6", "Rare severe errors caught before ship", "canary too slow; shadow needed", "open")]
fig, ax = canvas(10, 4.4, 10, 6.6)
for i, (k, d, r, s) in enumerate(items):
    y = 5.9 - i * 1.0
    ax.text(0.2, y, k, fontsize=9.5, fontweight="bold", color=CH); ax.text(1.0, y, d, fontsize=9, color=CH)
    ax.text(5.6, y, r, fontsize=8.5, color=CH); ax.text(9.4, y, s, fontsize=9.5, color=TEAL if s == "met" else CORAL, fontweight="bold")
save(fig, "ch34-fig08-scoreboard")
