# gcp/serving: static GKE artefacts for Chapter 5C

**Status: statically reviewed only. Needs a Google Cloud project, GKE and GPUs. None of these files has been applied to a cluster.**

They follow Google's tutorials as read on 1 December 2026:

- "Serve Gemma open models using GPUs on GKE with vLLM" (Gemma 4 on G4 / RTX PRO 6000)
- "Deploy GKE Inference Gateway" and "About GKE Inference Gateway" (v1 `InferencePool`; GA)
- "Serve an LLM using TPU Trillium on GKE with vLLM" (HPA on `vllm:num_requests_waiting`)
- "Serve LLMs on GKE with a cost-optimised and high-availability GPU provisioning strategy" (ComputeClass with Spot and flex-start; **Preview** at the time of reading)

Halcyon-specific choices: zones pinned to `europe-west2-b` / `europe-west2-c`, where the dated GPU availability table lists G4; no TPU is listed in `europe-west2`. Image tags must be pinned by digest before use; `:gemma4` is the tutorial's tag, not a reproducible reference. Gemma 4 is published under Apache 2.0, so no Hugging Face token is used here; if you switch to a gated model, mount the token from Secret Manager, never inline.

| File | What it is |
|---|---|
| `computeclass-g4-london.yaml` | ComputeClass: on-demand G4 in London first, then flex-start (Preview) |
| `vllm-gemma4-31b-g4.yaml` | Deployment and Service for Gemma 4 31B on one RTX PRO 6000 |
| `inference-pool.yaml` | Gateway, InferencePool (v1) and HTTPRoute for the internal gateway |
| `hpa-queue-depth.yaml` | HPA on the vLLM waiting-queue metric via Managed Service for Prometheus |
| `podmonitoring.yaml` | Scrape vLLM metrics |

`tests/test_serving.py::test_static_manifests` parses every file and checks invariants (pinned region labels, requests equal limits for GPUs, no inline secrets). It does not prove the manifests work.
