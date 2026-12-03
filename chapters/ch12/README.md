# Chapter 12: Tools, MCP and Enterprise System Integration

**Part III: Agent Engineering** · *Enterprise AI on Google Cloud* by Rajesh Ranjan Mahapatra

## Learning Outcomes

- Expose legacy enterprise APIs safely through Model Context Protocol (MCP) servers.
- Enforce narrow tool schemas, read-versus-write scopes and per-call idempotency keys.
- Isolate tool credentials from model prompts via token exchange and gateway mediation.
- Handle downstream timeouts, circuit breakers and partial-failure compensation cleanly.

## Run Verified Tests for This Chapter

```bash
python3 chapters/ch12/run_chapter_tests.py
```

Mapped test suites:
- `gcplab_ext/tests/test_agentsys_arms.py`

## Chapter Code Listings (9 files)

- [`listings/listing_01.json`](listings/listing_01.json) (`json`)
- [`listings/listing_02.py`](listings/listing_02.py) (`python`)
- [`listings/listing_03.py`](listings/listing_03.py) (`python`)
- [`listings/listing_04.json`](listings/listing_04.json) (`json`)
- [`listings/listing_05.sh`](listings/listing_05.sh) (`bash`)
- [`listings/listing_06.json`](listings/listing_06.json) (`json`)
- [`listings/listing_07.sh`](listings/listing_07.sh) (`bash`)
- [`listings/listing_08.py`](listings/listing_08.py) (`python`)
- [`listings/listing_09.sh`](listings/listing_09.sh) (`bash`)
