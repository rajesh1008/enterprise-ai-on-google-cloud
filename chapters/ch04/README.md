# Chapter 4: Cloud Landing Zones, Identity and Network Architecture

**Part I: Enterprise AI Foundations** · *Enterprise AI on Google Cloud* by Rajesh Ranjan Mahapatra

## Learning Outcomes

- Architect a VPC Service Controls (VPC-SC) perimeter isolating models, data and agent runtimes.
- Configure Workload Identity Federation, CMEK encryption and least-privilege IAM for agents.
- Design multi-project folder hierarchies separating sandbox, validation and regulated production.
- Verify egress restriction and Private Service Connect boundaries with automated probes.

## Run Verified Tests for This Chapter

```bash
python3 chapters/ch04/run_chapter_tests.py
```

Mapped test suites:
- `gcplab_ext/tests/test_signed_admission.py`
- `gcplab_ext/tests/test_security_assurance.py`

## Chapter Code Listings (12 files)

- [`listings/listing_01.txt`](listings/listing_01.txt) (`txt`)
- [`listings/listing_02.py`](listings/listing_02.py) (`python`)
- [`listings/listing_03.txt`](listings/listing_03.txt) (`txt`)
- [`listings/listing_04.txt`](listings/listing_04.txt) (`txt`)
- [`listings/listing_05.tf`](listings/listing_05.tf) (`hcl`)
- [`listings/listing_06.txt`](listings/listing_06.txt) (`txt`)
- [`listings/listing_07.tf`](listings/listing_07.tf) (`hcl`)
- [`listings/listing_08.py`](listings/listing_08.py) (`python`)
- [`listings/listing_09.json`](listings/listing_09.json) (`json`)
- [`listings/listing_10.tf`](listings/listing_10.tf) (`hcl`)
- [`listings/listing_11.tf`](listings/listing_11.tf) (`hcl`)
- [`listings/listing_12.tf`](listings/listing_12.tf) (`hcl`)
