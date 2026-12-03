"""Chapter 5A: continuous-training pipeline for the PD model (Kubeflow Pipelines v2 DSL).

STATUS: compiled offline with kfp 2.18.2 by `python pipeline_credit.py` (writes
pipeline_credit.yaml). NOT submitted to Gemini Enterprise Agent Platform Pipelines by
the book's build: submission needs a project, a pipeline root bucket and a service
account. The components wrap the same gcplab_ext.credit code the offline lab runs, so
the pipeline and the laptop lab share one implementation.

Shape: train -> evaluate -> gate -> (register candidate) ; promotion to champion is a
separate, human-signed step and is deliberately NOT in the pipeline.
"""
from kfp import dsl, compiler

IMAGE = "europe-west2-docker.pkg.dev/PROJECT/gcplab/gcplab-ext:2026-12-01"  # placeholder; build from labs/gcplab_ext


@dsl.component(base_image=IMAGE)
def train_and_evaluate(seed: int, metrics: dsl.Output[dsl.Metrics], record: dsl.Output[dsl.Artifact]) -> str:
    import json
    from pathlib import Path
    from gcplab_ext.credit.run_lab import main
    rec, _, _ = main(Path(record.path), Path("/tmp/work"))
    fam = rec["champion_family"]
    m = rec["models"][fam]["oot_calibrated"]
    for k in ("auc", "ece", "brier"):
        metrics.log_metric(f"oot_{k}", m[k])
    metrics.log_metric("air", rec["fairness_oot"]["adverse_impact_ratio"])
    return json.dumps({"oot_auc": m["auc"], "oot_ece": m["ece"],
                       "air": rec["fairness_oot"]["adverse_impact_ratio"],
                       "score_psi": rec["score_psi_dev_to_oot"]})


@dsl.component(base_image=IMAGE)
def automated_gates(evidence_json: str) -> str:
    import json
    from gcplab_ext.credit.registry import GATES
    e = json.loads(evidence_json)
    failures = []
    if e["oot_auc"] < GATES["oot_auc_min"]: failures.append("auc")
    if e["oot_ece"] > GATES["oot_ece_max"]: failures.append("ece")
    if e["air"] < GATES["air_min"]: failures.append("air")
    if e["score_psi"] > GATES["score_psi_max"]: failures.append("psi")
    return "pass" if not failures else "fail:" + ",".join(failures)


@dsl.component(base_image=IMAGE)
def register_candidate(gate_result: str, record: dsl.Input[dsl.Artifact]) -> str:
    # In production: upload to Model Registry as a new version with alias 'candidate'
    # (google.cloud.aiplatform Model.upload with parent_model=...). Never 'champion'.
    if gate_result != "pass":
        raise RuntimeError(f"automated gates failed: {gate_result}")
    return "candidate-registered"


@dsl.pipeline(name="halcyon-pd-continuous-training",
              description="Train, evaluate and gate the PD model; promotion is human-signed and out of band.")
def pd_pipeline(seed: int = 20261201):
    t = train_and_evaluate(seed=seed)
    g = automated_gates(evidence_json=t.outputs["Output"])
    register_candidate(gate_result=g.output, record=t.outputs["record"])


if __name__ == "__main__":
    compiler.Compiler().compile(pd_pipeline, "pipeline_credit.yaml")
    print("compiled pipeline_credit.yaml")
