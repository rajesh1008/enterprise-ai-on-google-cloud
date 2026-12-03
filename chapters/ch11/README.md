# Chapter 11: Agent Runtime, Sessions, Memory and State

**Part III: Agent Engineering** · *Enterprise AI on Google Cloud* by Rajesh Ranjan Mahapatra

## Learning Outcomes

- Separate ephemeral turn state, durable session stores and governed long-term memory.
- Deploy agents on Vertex AI Agent Runtime with deterministic checkpointing and replay.
- Apply retention TTLs, PII scrubbing and tenant isolation across session and memory stores.
- Debug state divergence and replay failures using immutable event logs.

## Run Verified Tests for This Chapter

```bash
python3 chapters/ch11/run_chapter_tests.py
```

Mapped test suites:
- `gcplab_ext/tests/test_agentsys.py`

## Chapter Code Listings (14 files)

- [`listings/listing_01.py`](listings/listing_01.py) (`python`)
- [`listings/listing_02.py`](listings/listing_02.py) (`python`)
- [`listings/listing_03.py`](listings/listing_03.py) (`python`)
- [`listings/listing_04.py`](listings/listing_04.py) (`python`)
- [`listings/listing_05.py`](listings/listing_05.py) (`python`)
- [`listings/listing_06.py`](listings/listing_06.py) (`python`)
- [`listings/listing_07.sh`](listings/listing_07.sh) (`bash`)
- [`listings/listing_08.py`](listings/listing_08.py) (`python`)
- [`listings/listing_09.py`](listings/listing_09.py) (`python`)
- [`listings/listing_10.py`](listings/listing_10.py) (`python`)
- [`listings/listing_11.py`](listings/listing_11.py) (`python`)
- [`listings/listing_12.py`](listings/listing_12.py) (`python`)
- [`listings/listing_13.py`](listings/listing_13.py) (`python`)
- [`listings/listing_14.sh`](listings/listing_14.sh) (`bash`)
