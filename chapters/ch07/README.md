# Chapter 7: GPU, TPU and Scalable Model Serving

**Part II: Models and Infrastructure** · *Enterprise AI on Google Cloud* by Rajesh Ranjan Mahapatra

## Learning Outcomes

- Size GPU and TPU serving fleets from KV-cache memory budgets, batching and p99 latency targets.
- Configure continuous batching, prefix caching and quantisation without degrading accuracy.
- Compare managed endpoints, GKE Autopilot and Cloud Run GPU for bursty versus steady traffic.
- Design autoscaling and admission control that survive queue build-up gracefully.

## Run Verified Tests for This Chapter

```bash
python3 chapters/ch07/run_chapter_tests.py
```

Mapped test suites:
- `gcplab_ext/tests/test_serving.py`

## Chapter Code Listings (1 files)

- [`listings/listing_01.sh`](listings/listing_01.sh) (`bash`)
