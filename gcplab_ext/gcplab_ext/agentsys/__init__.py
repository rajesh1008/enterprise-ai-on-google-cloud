"""Chapter 27A: distributed agent systems lab (offline, deterministic, synthetic).

Modules: systems (simulated systems of record with fault injection), store (SQLite
event store with optimistic concurrency, outbox and inbox), broker (at-least-once
broker), dualwrite (E1), concurrency (E2), retries (E3), saga (E4), contracts (E6),
hierarchy (E7), durable (E8). `run_lab` runs everything and writes
runs/ch27a_agentsys_lab.json. The protocol arms (real MCP, A2A, LangGraph and ADK
packages, no model, no network beyond 127.0.0.1) live in `arms/` and need
requirements-agentsys.txt.
"""
