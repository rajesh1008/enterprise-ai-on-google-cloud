# Chapter 14: Bounded Autonomy, Human Approval and Transaction Safety

**Part III: Agent Engineering** · *Enterprise AI on Google Cloud* by Rajesh Ranjan Mahapatra

## Learning Outcomes

- Classify actions into read, reversible draft, dual-control approval and prohibited tiers.
- Build human-in-the-loop approval queues presenting evidence, diffs and confidence clearly.
- Guarantee transactional safety via two-phase commit, saga compensation and outbox patterns.
- Audit approval latency, rubber-stamping rates and override reasons continuously.

## Run Verified Tests for This Chapter

```bash
python3 chapters/ch14/run_chapter_tests.py
```

Mapped test suites:
- `gcplab_ext/tests/test_agentsys.py`
- `halcyon_enterprise_platform/test_halcyon_e2e.py`

## Chapter Code Listings (4 files)

- [`listings/listing_01.yaml`](listings/listing_01.yaml) (`yaml`)
- [`listings/listing_02.py`](listings/listing_02.py) (`python`)
- [`listings/listing_03.py`](listings/listing_03.py) (`python`)
- [`listings/listing_04.sh`](listings/listing_04.sh) (`bash`)
