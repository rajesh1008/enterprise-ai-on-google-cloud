# gcp/ctx — Chapter 17A, Google Cloud side (STATIC)

| File | What it is | Status |
|---|---|---|
| `adk_context.py` | ADK `App` with token-based `EventsCompactionConfig` and (experimental) `ContextCacheConfig`; Memory Bank scope-exact similarity retrieval with a metadata filter; `IngestEvents` with an event-count and idle trigger; revision rollback | **Static.** `python -m py_compile` passes. Never imported or run: needs a GCP project, Agent Runtime and Memory Bank. Names checked against documentation read 1 Dec 2026. |

Nothing here was executed. No Gemini, Sessions, Memory Bank, context-cache or CountTokens call was made for Chapter 17A.
Every reliability number in the chapter comes from the offline harness in `gcplab_ext/ctx/` and its deterministic
stand-in readers. A Gemini arm would replace `reader.answer` with a model call and keep everything else; that arm
has not been run.
