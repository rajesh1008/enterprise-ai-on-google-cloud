# gcp/agentsys: Chapter 27A reference artefacts (static)

| File | What | Status |
|---|---|---|
| `remediation_saga.workflows.yaml` | Cloud Workflows saga: compensatable steps, approval callback (5-day timeout), pivot, retriable tail, keyed calls, reverse-order compensation | **Static.** YAML parsed and invariants checked by `tests/test_agentsys_static.py`; never deployed. Needs GCP. |
| `outbox_spanner.sql`, `outbox_relay.py` | Case events with optimistic versioning and a transactional outbox in Spanner; relay to Pub/Sub with ordering keys | **Static.** `py_compile` passes; never run. Needs GCP. |
| `consumer_exactly_once.py` | Pull subscriber with exactly-once delivery and `ack_with_response`, idempotency key to the ledger | **Static.** Never run. Needs GCP. |
| `adk_remediation.py` | ADK 2 graph Workflow with `RetryConfig(jitter=0.0)` and `ResumabilityConfig` | Workflow shape **executed locally without a model** in `arms/run_arms.py`; the App/deployment parts **static**. |
| `a2a_on_agent_runtime.py` | A2A agent on Agent Runtime via the `A2aAgent` template | **Static; A2A on Agent Runtime is Preview.** Needs GCP. |

No credentials are included; every client uses Application Default Credentials at run time.
