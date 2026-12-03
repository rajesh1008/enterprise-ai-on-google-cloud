# Chapter 22: Evaluation Science, Agent Simulation and Shadow Deployments

**Part V: Enterprise Platform and Assurance** · *Enterprise AI on Google Cloud* by Rajesh Ranjan Mahapatra

## Learning Outcomes

- Design stratified evaluation suites with deterministic graders, calibrated LLM judges and confidence intervals.
- Run multi-turn synthetic user simulations exposing edge cases before live traffic.
- Operate shadow deployments comparing candidate agents against live production safely.
- Block releases whenever any critical segment regresses, even if the overall mean improves.

## Run Verified Tests for This Chapter

```bash
python3 chapters/ch22/run_chapter_tests.py
```

Mapped test suites:
- `gcplab_ext/tests/test_evalscience_integrated.py`
- `gcplab_ext/tests/test_evalscience_paired.py`

## Chapter Code Listings (9 files)

- [`listings/listing_01.yaml`](listings/listing_01.yaml) (`yaml`)
- [`listings/listing_02.py`](listings/listing_02.py) (`python`)
- [`listings/listing_03.py`](listings/listing_03.py) (`python`)
- [`listings/listing_04.py`](listings/listing_04.py) (`python`)
- [`listings/listing_05.sh`](listings/listing_05.sh) (`bash`)
- [`listings/listing_06.txt`](listings/listing_06.txt) (`txt`)
- [`listings/listing_07.py`](listings/listing_07.py) (`python`)
- [`listings/listing_08.py`](listings/listing_08.py) (`python`)
- [`listings/listing_09.sh`](listings/listing_09.sh) (`bash`)
