# gcplab_ext: companion code for Chapters 3A, 5A, 5B, 5C, 17A, 21A, 22A and 27A

This package extends the book's `gcplab` companion code (v2.9). **All data is synthetic.** No credentials, keys or customer data are included, and none are needed for the offline labs.

## Status of every item (as of 1 December 2026)

| Item | What it does | Status |
|---|---|---|
| `gcplab_ext/dataeng/` (copybook, events, contract, contracts/*.yaml, pipeline, reconcile, quality, lineage, governance, features, corpus, run_lab) | Synthetic core-banking CDC stream (cp037 copybook, duplicates, out-of-order, malformed, held-back and a v3→v4 release); ODCS v3.2.0 contracts validated against the vendored JSON Schema; governed vs naive Beam pipeline with canary quarantine and dead-letter; reconciliation against source truth; seven quality rules; OpenLineage 2-0-2 events validated against vendored schemas; default-deny role masking; point-in-time features and a leakage experiment; corpus day-two maintenance | **Executed** offline on the Apache Beam 2.78.0 DirectRunner (Prism, LOOPBACK). 26 tests pass. Results in `runs/ch03a_dataeng_lab.json` and `runs/ch03a_lineage_events.jsonl`, byte-identical on rerun. **No Dataflow, Pub/Sub, BigQuery or Knowledge Catalog call was made.** |
| `gcp/dataeng/` (Terraform for Pub/Sub, BigQuery, Dataflow, Knowledge Catalog, Lakehouse; Avro schema; continuous query, Iceberg, row-access and point-in-time SQL; `cdc_options.md`) | Halcyon's London reference build for Chapter 3A | Terraform 1.17.2 `fmt` and `validate` **passed** with google/google-beta 8.12.0; **never planned or applied**. SQL **statically reviewed** against documentation read 1 Dec 2026. **Needs GCP.** |
| `figsrc/ch03a_figures.py` | Renders Figures 3A.1–3A.4 from `runs/ch03a_dataeng_lab.json` | **Executed**; byte-deterministic across reruns |
| `gcplab_ext/kg/` (ontology, world, sources, extract, resolve, build, graph, quality, access, screening, evidence, agent, retrieval, run_lab) | Chapter 21A: synthetic corporate KYC world (12 designed cases, 120 background companies, 384 documents); rule-based extraction; entity resolution with blocking, cannot-link and graph context; bitemporal ownership graph with edge provenance and audience; quality checks; beneficial-ownership policy; role-filtered KYC/UBO investigation agent with hashed evidence packs; vector vs chained vs graph retrieval comparison | **Executed** offline in plain Python (scikit-learn TF-IDF). 21 tests pass. Results in `runs/ch21a_kg_lab.json` and `runs/ch21a_evidence_CL06.json`, byte-identical on rerun. **No Spanner, BigQuery, Gemini or Entity Reconciliation API call was made.** |
| `gcp/kg/` (Spanner schema and property graph, access views and roles, GQL queries, Terraform) | Halcyon's Spanner Graph design for Chapter 21A (Enterprise edition, `regional-europe-west2`) | Terraform 1.17.2 `fmt` and `validate` **passed** with google 8.12.0; **never planned or applied**. DDL, GQL and grants **static**, reviewed against documentation read 1 Dec 2026; graph algorithms are **Preview**. **Needs GCP.** |
| `figsrc/ch21a_figures.py` | Renders Figures 21A.1–21A.4 from `runs/ch21a_kg_lab.json` | **Executed**; byte-deterministic across reruns |
| `gcplab_ext/ctx/` (core, world, reader, assemble, run_lab) | Chapter 17A: offline context-ablation harness. Synthetic policies (12 topics with superseded, out-of-scope and chat-note distractors), 1,600 filler sections, 60 customers' dated preference statements with poisoning and wrong-key writes, 80 adverse-media alerts with 22 injections, 60 case histories, 48-tool registry; governed assembler with manifest; BM25; injection screen; four compressors; five memory designs; two deterministic stand-in readers (R0 ideal, R1 limited, parameters in `reader.py`) | **Executed** offline in plain Python; no new dependency. 13 tests pass. Results in `runs/ch17a_context_lab.json` and `runs/ch17a_manifest_example.json`, byte-identical on rerun. **No language model was called; every accuracy figure is a stand-in reader's. Token counts are a regex approximation, not Gemini's tokenizer.** |
| `gcp/ctx/` (`adk_context.py`) | ADK `EventsCompactionConfig` and `ContextCacheConfig` (experimental), Memory Bank retrieval with a metadata filter, IngestEvents, revision rollback | **Static**; `py_compile` passes; written against documentation read 1 Dec 2026; **never run. Needs GCP.** |
| `figsrc/ch17a_figures.py` | Renders Figures 17A.1–17A.4 from `runs/ch17a_context_lab.json` | **Executed**; byte-deterministic across reruns |
| `evidence/gcplab_runs_2026-11/` | Run records recovered from the gcplab 1.5 and 2.9 releases | Archival; see its README |
| `figsrc/original_ch28_48/` | Recovered figure sources for original Chapters 28–48 | Archival; see its README |
| `gcplab_ext/agentsys/` (systems, store, broker, dualwrite, concurrency, retries, saga, eventsourcing, contracts, hierarchy, durable, run_lab) | Chapter 27A: SQLite event store with expected-version appends, transactional outbox and inbox; at-least-once broker; six simulated systems of record with fault injection; E1 dual write vs outbox; E2 optimistic concurrency, leases and fencing; E3 ambiguous timeouts, layered retries and retry budgets; E4 four saga designs with a pivot; E5 event sourcing, upcasting and plan-bound approvals; E6 four-layer tool contracts; E7 capability negotiation and a hierarchical team under attenuated, signed grants; E8 durable replayed workflows with version markers | **Executed** offline in plain Python with `jsonschema` (already in `requirements.txt`); no network, no credentials. 12 tests pass (`tests/test_agentsys.py`). Results in `runs/ch27a_agentsys_lab.json`, byte-identical on rerun and in both environments. **Fault rates are assumptions; workers are seeded stand-ins; no model was called.** |
| `gcplab_ext/agentsys/arms/` (mcp_server, a2a_partner, run_arms) | Chapter 27A protocol arms with real packages on 127.0.0.1: MCP server and client (`mcp` 2.3.0, protocol 2026-07-28) over 1,200 calls; two A2A 1.0 servers (`a2a-sdk` 1.4.0) with and without `messageId` deduplication, version negotiation; LangGraph 1.2.24 interrupt and checkpointer; ADK 2.15.1 graph workflow with `RetryConfig` | **Executed** locally in a separate environment from `requirements-agentsys.txt`. 3 tests pass (`tests/test_agentsys_arms.py`; skipped where the packages are absent). Results in `runs/ch27a_protocol_arms.json`, byte-identical on rerun. **No model call, no Google Cloud call.** |
| `gcp/agentsys/` (`remediation_saga.workflows.yaml`, `outbox_spanner.sql`, `outbox_relay.py`, `consumer_exactly_once.py`, `adk_remediation.py`, `a2a_on_agent_runtime.py`) | Cloud Workflows saga with pivot, callback approval and keyed compensations; Spanner event, outbox and inbox tables; outbox relay; Pub/Sub exactly-once consumer; ADK workflow with retry and resumability; A2A agent on Agent Runtime (Preview) | **Static**; YAML parsed and invariant-checked, Python `py_compile` passes (2 tests in `tests/test_agentsys_static.py`); **never deployed. Needs GCP.** |
| `figsrc/ch27a_figures.py` | Renders Figures 27A.1–27A.4 from `runs/ch27a_agentsys_lab.json` | **Executed**; byte-deterministic across reruns |
| `gcplab_ext/credit/` (data, features, metrics, train, registry, service, agent_tool, run_lab) | Synthetic PD data with a temporal split; logistic vs monotonic GBM; Platt calibration; paired bootstrap; fairness; PSI/JSD; skew probe; two-signature registry; typed idempotent scoring service; deterministic agent routing; drift scenario | **Executed** offline. 13 tests pass. Results in `runs/ch05a_credit_lab.json`; reruns are identical apart from timings. |
| `gcplab_ext/adapt/compare.py`, `trainset.py`, `rules.py`, fixtures | Rules vs n-gram classifier vs retrieval kNN vs contaminated classifier, on the Chapter 1 fixture (52) and a fresh paraphrase set (40); Wilson intervals; exact McNemar; 4-gram contamination | **Executed** offline. 5 tests pass. Results in `runs/ch05b_adapt_compare.json`. |
| `gcplab_ext/adapt/gemini_arms.py` | Gemini zero-shot, retrieval-few-shot and tuned-model classification; SFT JSONL export; tuning-job submission | JSONL export **executed** (tested). Model calls and tuning **statically reviewed only — needs a GCP project** and a residency decision (tuning for Gemini 3-series runs only in the `us`/`eu` multi-regions). |
| `gcp/credit/bqml_credit_pd.sql` | BigQuery ML logistic and boosted-tree models registered to Model Registry; ML.EVALUATE / ML.EXPLAIN_PREDICT | **Statically reviewed** against documentation; **needs GCP** (dataset in `europe-west2`) |
| `gcp/credit/pipeline_credit.py` → `pipeline_credit.yaml` | KFP v2 training/evaluation/gate pipeline | **Compiled** offline with kfp 2.18.2; **not submitted** |
| `gcp/credit/monitoring_v2_config.py` | Model Monitoring v2 objective configuration (Preview service) | **Statically reviewed**; **needs GCP** and a preview exception |
| `figsrc/ch05ab_figures.py` | Renders Figures 5A.1–5A.3 and 5B.1 from `runs/` only | **Executed**; output is byte-deterministic across reruns |
| `gcplab_ext/serving/` (accelerators, memory, batching, specdec, quant, routing, capacity, run_lab) | Weight and KV-cache calculator from published Gemma 4 `config.json` files (fixtures, read 1 Dec 2026); fit and roofline decode bound per accelerator; static vs continuous batching simulation; speculative-decoding closed form with Monte Carlo check; quantisation round trip on synthetic weights; prefix-affinity routing simulation; replica sizing and reserved-vs-on-demand break-even | **Executed** on CPU. 17 tests pass. Results in `runs/ch05c_serving_lab.json`, byte-identical on rerun. **Arithmetic and simulation only: nothing is measured on a GPU or TPU; every price is hypothetical.** |
| `gcp/serving/*.yaml` (ComputeClass, vLLM Gemma 4 31B on G4, Gateway + InferencePool v1 + HTTPRoute, HPA on queue depth, PodMonitoring) | Halcyon's London reference deployment for self-hosted serving | **Statically reviewed only; needs GCP, GKE and GPUs.** Parsed and invariant-checked by a test; never applied. Flex-start for GKE inference was Preview on 1 Dec 2026. Pin the image by digest before use. |
| `figsrc/ch05c_figures.py` | Renders Figures 5C.1–5C.5 from `runs/ch05c_serving_lab.json` and closed-form functions | **Executed**; byte-deterministic across reruns |

## Run

```bash
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
export OMP_NUM_THREADS=2      # important on shared machines; unbounded threads stalled a run
PYTHONPATH=. python -m gcplab_ext.dataeng.run_lab   # Chapter 3A; Beam downloads the Prism runner on first use
python -m gcplab_ext.credit.run_lab
python -m gcplab_ext.adapt.compare
python -m gcplab_ext.serving.run_lab
python -m pytest -q tests     # 109 pass, 1 skipped (the arm tests need requirements-agentsys.txt)
python figsrc/ch03a_figures.py figs
PYTHONPATH=. python -m gcplab_ext.kg.run_lab        # Chapter 21A; about six seconds
PYTHONPATH=. python -m gcplab_ext.ctx.run_lab       # Chapter 17A; under twenty seconds
PYTHONPATH=. python -m gcplab_ext.agentsys.run_lab  # Chapter 27A; a few seconds
python figsrc/ch27a_figures.py figs
python figsrc/ch21a_figures.py figs
python figsrc/ch05ab_figures.py figs
python figsrc/ch05c_figures.py figs
```

Chapter 27A protocol arms (separate environment):

```bash
python -m venv .venv-agentsys && . .venv-agentsys/bin/activate && pip install -r requirements-agentsys.txt
PYTHONPATH=. python -m gcplab_ext.agentsys.arms.run_arms   # writes runs/ch27a_protocol_arms.json; under a minute
python -m pytest -q tests/test_agentsys_arms.py
```

## Known gaps

- The historical Chapter 5A registry used pickle. The C234 registry now exports only the specified logistic pipeline as bounded, validated JSON and refuses legacy pickle files and unsupported models. The original run receipt is retained; retrain or export in a trusted training environment. The mutable index still requires independent release provenance and production hardening.
- The fresh paraphrase set was written by the same author as the training templates, although independently of them. Treat it as a weak test of generalisation.
- None of the Google Cloud artefacts has been run against a live project.
- The serving calculators use vendor specifications and published configuration files. Real usable memory, achieved bandwidth and engine overheads differ; load-test before booking capacity.
- The Gemma 4 configuration fixtures were downloaded from Hugging Face on 1 December 2026 (SHA-256 recorded in `reports/research-verification-C217.md`). Gemma 4 is published under Apache 2.0.
- The Chapter 3A event stream, contracts and corpus are synthetic. The lab demonstrates mechanisms; its counts are not production measurements.
- The Chapter 21A companies, people, trusts, filings, lists and investigations are synthetic; the designed cases were written with their answers. The beneficial-ownership policy is an example, not legal advice. No new dependencies were added for Chapter 21A.
- `gcp/dataeng/terraform` excludes the `.terraform` provider cache; run `terraform init` to fetch providers.
- The Chapter 27A customers, cases, partner agency, agent cards and faults are synthetic, and the fault rates are assumptions. The grant-signing constant in `hierarchy.py` is a published lab value, not a secret; production signing belongs in Cloud KMS. The arm environment pins `mcp`, `a2a-sdk`, `langgraph` and `google-adk`; these change weekly, so rerun the arms before relying on a behaviour.


## Chapter 22A — voice gateway (2 December 2026; partial coverage)

`gcplab_ext/voice/`: local deterministic media-generation and authority simulator, with 18 original gateway tests and seven assurance tests. From the package root, run `python -m unittest discover -s tests -p 'test_voice*.py' -v`, `python -m gcplab_ext.voice.run_lab` and `python -m gcplab_ext.voice.assurance`. Python standard library only for these modules. Results in `runs/ch22a_voice_lab.json`, `runs/ch22a_voice_assurance.json` and `runs/ch22a_voice_tests.txt`. 25 targeted tests passed. No speech, audio/video device, Gemini, GCP, real telephony, or authenticated handoff executed. V3 contains a deliberate semantic failure, so passing the tests does not certify voice quality. Prior full-suite results above are historical; only the new targeted suite was rerun in this execution. The source for the figures is in `figsrc/voice22a/` (Graphviz and matplotlib required). No credentials or private customer data are required.

### Extended voice assurance

Run the same voice test discovery command for V1–V4 (50 targeted tests passed, including 25 new tests). `python -m gcplab_ext.voice.media_local` runs V5 using locally installed eSpeak, FFmpeg, Chromium and Playwright, with synthetic HTML and speech. Results: `runs/ch22a_delivery_tests.txt` and `runs/ch22a_media_local.json`. No live cloud, real telephone or speech-quality claims. The browser fixture is not a hardened sandbox. The new code does not alter historic V1–V3 fixtures or solve the residual wrong-task intent failure.


## Integrated voice delivery and media evidence (V6–V8)

From the extension root, run `PYTHONPATH=. python -m pytest -q tests/test_voice.py tests/test_voice_assurance.py tests/test_voice_delivery.py tests/test_voice_stream_guard.py tests/test_voice_media_retrieval.py`. The new media tests need NumPy and Pillow. For actual local PCM and keyboard/browser checks, install eSpeak, FFmpeg, Chromium and Playwright with the Chromium executable at `/usr/bin/chromium`, then run `PYTHONPATH=. python -m gcplab_ext.voice.stream_local`. No cloud credentials, private caller data or external site access are needed. The browser page is controlled synthetic training material, not a hardened hostile-code sandbox. Local PCM is handed to a memory sink; no device playback. The 16 retrieval trials use constructed tones and raster descriptors rather than learned embeddings. The 12 confirmation trials reuse historical mock inputs and add independent fixture confirmations; do not interpret the results as speech or intent-model accuracy. Historical V3 wrong-task read preserved. See `runs/ch22a_voice_integrated_C225.json` and `runs/ch22a_voice_tests_C225.txt`.


## C226 Halcyon CFO analytical agent (local synthetic evidence)

From the archive's gcplab_ext root run `PYTHONPATH=. python -m gcplab_ext.analytics.cfo` and `PYTHONPATH=. python -m pytest -q tests/test_cfo_analytics.py`. Standard Python SQLite and pytest; no credentials or cloud deployment. The typed semantic plan is not arbitrary SQL parsing; independent Python calculation and fixture ledger constants check actual scoped SQLite queries. The BigQuery and Looker sketches are static except local statement construction. No live SDK, permission propagation, cost benchmark, model accuracy, privacy release or delivery-time revocation claim. See `runs/ch19_cfo_C226.json`, `runs/ch19_cfo_tests_C226.txt`, `fixtures/analytics/halcyon_cfo_v1.json` and `cloud/analytics/`.

### Chapter 19: close versions, claim delivery and fixed-cohort releases

`PYTHONPATH=. python -m gcplab_ext.analytics.close_control` prints the deterministic synthetic report receipt; `PYTHONPATH=. pytest -q tests/test_cfo_analytics.py tests/test_cfo_close_control.py` reruns the previous and new local tests. Requires Python 3.10+ and pytest; SQLite from the standard library. `draft_for_trusted_renderer` is a trusted in-process method, never an external endpoint. Pending IDs are local handles, not bearer credentials. No model, real ledger, external FX feed, general SQL parser, cloud or distributed release gate. Fixed cohorts do not provide formal privacy. See Chapter 19 for further implementation and acceptance requirements.

### Chapter 26 — multi-department platform (C228)

From the `gcplab_ext` root, run `PYTHONPATH=. python -m gcplab_ext.platform.run_lab` and `PYTHONPATH=. python -m pytest -q tests/test_platform_fabric.py`. Python 3.10+ and SQLite from the standard library; pytest is needed for the tests. The synthetic fixture covers six departments, typed routes, a persistent local admission ledger, per-tenant namespace and purpose checks, reservations, idempotency, fair job dispatch, settlement and retirement. No live provider, cloud identity, network isolation, protocol calls, embedding retrieval, signed attestation, distributed policy propagation, production cost data or hosted developer portal is exercised. Run only with synthetic resources; the control plane and settlement functions are trusted lab code, not public endpoints. See `runs/ch26_platform_C228.json` and `runs/ch26_platform_tests_C228.txt`. This is not a security boundary against direct database access. SQLite write serialization is a single-database guarantee, not a distributed consensus or external side-effect guarantee.

### Chapter 26 — delegated platform assurance and capacity accounting

Install `requirements-platform-assurance.txt` in an isolated environment, then run `PYTHONPATH=. python -m gcplab_ext.platform.run_assurance` and `PYTHONPATH=. python -m pytest -q tests/test_platform_fabric.py tests/test_platform_assurance.py`. Actual SQLite and Ed25519 verification with public deterministic test-only keys; no live identity, provider, remote tool, peer agent or cloud billing. Four-process claim test is local to one database. Finite deficit schedule uses estimated scalar capacity. Route descriptors are not protocol implementations. Meter signer and workload digest are fixture authorities, not verified external sources. Old C228 evidence retained. See `runs/ch26_assurance_C229.json`, `runs/ch26_platform_tests_C229.txt`, `figsrc/platform/fenced_dispatch.dot`.

### Chapter 30 — risk-stratified evaluation and paired release assurance (C230)

In an isolated Python environment install `requirements-evalscience.txt`. From this directory run `python -m gcplab_ext.evalscience.run_paired` and `python -m pytest -q tests/test_evalscience_paired.py`. The 270 deterministic synthetic cases are imposed test fixtures, not a random sample or independent held-out model evaluation. The output illustrates exact one-sided bounds, conservative simultaneous risk gates, paired comparisons, planned-look allocation, judge diagnostics and cost per verified completion. It deliberately retains a candidate duplicate commit and denies both releases. No model, cloud service, independent human ratings, production outcome or causal effect is measured. `runs/ch30_eval_C230.json` contains the deterministic numerical receipt. The prior Chapter 30/31 run records remain unchanged.


## C231 integrated evaluation
From this root: `PYTHONPATH=. python -m gcplab_ext.evalscience.integrated fixtures/evalscience` and `PYTHONPATH=. pytest -q tests/test_evalscience_paired.py tests/test_evalscience_integrated.py`. Use requirements-evalscience.txt and requirements-platform-assurance.txt plus prior component dependencies. Fixture inputs and expected labels are separate and hash-pinned. No network, real credentials or actual bank data. Receipt has case-level observations plus distinct imposed numerical/score fixtures; no representative statistical claim.

## C232 SRE recovery (local)
Run `PYTHONPATH=. python -m pytest -q tests/test_sre_recovery.py tests/test_sre_operations.py`; `PYTHONPATH=. python -m gcplab_ext.sre.recovery`; `PYTHONPATH=. python -m gcplab_ext.sre.operations`. Python 3.13, SQLite standard library, pytest and OpenTelemetry SDK for the actual in-memory trace test. Uses temporary synthetic files only. Timings vary across runs. No cloud, independent region, live sink or network export. A held unknown letter must not be auto-retried.

## C233 restore assurance (local)
Run `PYTHONPATH=. python -m pytest -q tests/test_sre_restore.py tests/test_sre_recovery.py tests/test_sre_operations.py` and `PYTHONPATH=. python -m gcplab_ext.sre.run_restore`. Python 3.13, SQLite standard library, pytest, OpenTelemetry SDK 1.42.1 used in this run. Temporary synthetic stores; child process intentionally killed while uncommitted. Separate local files, not independent regions. Trusted witness holds full payloads; fence enforced inside local sink only. No network services. Queue logical clock, observed timings vary. Earlier held unknown letter and receipts unchanged.

## C234 security assurance and credit format
Run `PYTHONPATH=. python -m pytest -q tests/test_security_assurance.py tests/test_credit_safe_format.py tests/test_credit.py` and `PYTHONPATH=. python -m gcplab_ext.security.run_assurance`. No real cloud or network calls. Ed25519 fixture key is public test material. Supplied verdicts and trusted source labels test policy, not model detection; synthetic advisory matching is not a CVE scanner. Data-only logistic export rejects unsupported models. See new receipts under runs; historical credit evidence retained.


## C235 signed credit admission and supply-chain evidence

From the companion root, run `PYTHONPATH=. python -m gcplab_ext.credit.run_lab --out /tmp/credit-c235.json --workdir /tmp/credit-c235-work` (use a new disposable work directory; the historical credit runner recreates its registry), then `PYTHONPATH=. python -m gcplab_ext.security.run_signed_admission /tmp/credit-c235-work/registry /tmp/security-c235-evidence`. Requires the credit laboratory packages and cryptography/packaging. `PYTHONPATH=. python -m pytest -q tests/test_signed_admission.py tests/test_security_assurance.py tests/test_credit_safe_format.py tests/test_credit.py` runs the targeted suite.

The deterministic fixture signing keys are public test keys, never production credentials. `SignedCreditLoader` is an opt-in local consumer for a pinned model, not an automatic security upgrade for all callers of the old registry or cached scoring service. It verifies actual model, selected software inventory and lineage file hashes before decoding bounded numerical JSON; there is no pickle fallback. The historical pickle file in the inherited evidence archive must not be loaded. Model/data/licence provenance is scoped to the generated fixture; the package inventory is partial and the two advisory checks are narrow version comparisons, not a CVE scan. The SQLite action gate has process-local trust and fixture source/guard attestations, not real authentication, Model Armor detection, network or distributed sink evidence. The prior negative tests and receipts are unchanged.

### Global governance and sovereignty (§4.14)
`PYTHONPATH=. python -m gcplab_ext.governance_c236.run` executes eleven separately specified synthetic decision fixtures. `PYTHONPATH=. python -m pytest -q tests/test_governance_c236.py` exercises 32 controls. The dated policy catalogue is intentionally incomplete. Its date field is a fixture activation date (for US notification rules and HHS guidance it is not a statutory commencement date). Only declared scope/location facts and evidence references are tested; no compliance, actual network, cloud or signatory assertion is made. Do not use the synthetic approval helper in a deployed gate. Policy digest pin is a local fixture constant, not an independent signing service.

### Global governance assurance extension
Run `PYTHONPATH=. python -m pytest -q tests/test_governance_c236.py tests/test_governance_c237.py` and `PYTHONPATH=. python -m gcplab_ext.governance_c237.run`. Requires cryptography, pytest and Playwright with Chromium at `/usr/bin/chromium`. Local synthetic policy and signed evidence fixtures, fairness arithmetic, rights/SQLite portability and keyboard/DOM exercise only; not a compliance certification, representative fairness evaluation, real accessibility audit or cloud exit. Public deterministic fixture signing keys must never be used outside these tests.

### Portfolio FinOps extension (C238)
Run `PYTHONPATH=. python -m pytest -q tests/test_finops_c238.py`, `PYTHONPATH=. python -m gcplab_ext.finops_c238.run` and `PYTHONPATH=. python -m gcplab_ext.finops_c238.visualise`. All tariffs, workload quantities, business labels, service latencies and energy quantities are synthetic assumptions; SQLite accounting and numerical analysis are executed locally. No live billing, model, hardware or adoption measurements.

### FinOps assurance extension (C239)
From the extracted gcplab_ext root run `PYTHONPATH=. python -m gcplab_ext.finops_c239.run` and `PYTHONPATH=. python -m pytest -q tests/test_finops_c238.py tests/test_finops_c239.py`. SQLite import and arithmetic executed locally. All tariffs, FX, statement entries, workload and labels are fictional; scheduler uses logical time, not real capacity. Prior C229/C231 receipts ingested but not joined at case level. No real cloud or financial/energy measurement.
