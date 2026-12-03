# Enterprise AI on Google Cloud — Companion Code Repository

**Author:** Rajesh Ranjan Mahapatra  
**Repository:** https://github.com/rajesh1008/enterprise-ai-on-google-cloud

This public repository contains the complete chapter-wise companion code (`chapters/ch01/` through `chapters/ch30/`), the **`gcplab_ext`** engineering library and Terraform/Google Cloud reference modules, the **`halcyon_enterprise_platform`** seven-agent capstone implementation, mathematical verification scripts, and **33 verified pytest suites**.

All local labs run cleanly without requiring live Google Cloud credentials (using deterministic synthetic fixtures and LiteLLM-compatible local harnesses). When a Google Cloud project is configured, the same agent code targets Gemini Enterprise Agent Platform endpoints in `europe-west2` (London) or your chosen region.

---

## Quick Start

```bash
git clone https://github.com/rajesh1008/enterprise-ai-on-google-cloud.git
cd enterprise-ai-on-google-cloud
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run the entire verified companion test suite
PYTHONPATH=gcplab_ext:. pytest -q gcplab_ext/tests halcyon_enterprise_platform/test_halcyon_e2e.py

# Run mathematical verification checks
python3 validation_receipts/math_verification.py

# Run tests for any specific chapter (example: Chapter 14)
python3 chapters/ch14/run_chapter_tests.py
```

---

## Repository Layout

- `chapters/ch01/` .. `chapters/ch30/` — Chapter-wise code workspaces with extracted listings, chapter READMEs, and per-chapter test runners.
- `gcplab_ext/` — Core Python packages (`adapt`, `agentsys`, `analytics`, `credit`, `ctx`, `dataeng`, `kg`, `serving`, `sre`, `finops`, `governance`, `security`), Terraform/cloud manifests, synthetic fixtures, and 32 pytest suites.
- `halcyon_enterprise_platform/` — End-to-end Halcyon Bank seven-agent production capstone (`fabric.py`, `journey.py`, `test_halcyon_e2e.py`).
- `validation_receipts/` — Reproducible mathematical verification script (`math_verification.py`) and recorded verification outputs.

---

## Chapter-Wise Code Index

### Part I: Enterprise AI Foundations

| Ch | Title | Code Workspace | Listings | Verified Tests |
|---|---|---|---|---|
| 01 | Enterprise AI Strategy and the Halcyon Reference Architecture | [`chapters/ch01`](chapters/ch01/) | 25 | `test_halcyon_e2e.py`, `test_platform_fabric.py` |
| 02 | The Google Cloud AI Estate and Model Selection | [`chapters/ch02`](chapters/ch02/) | 9 | `test_platform_fabric.py`, `test_adapt.py` |
| 03 | Enterprise Data Engineering and Knowledge Governance | [`chapters/ch03`](chapters/ch03/) | 6 | `test_dataeng.py` |
| 04 | Cloud Landing Zones, Identity and Network Architecture | [`chapters/ch04`](chapters/ch04/) | 12 | `test_signed_admission.py`, `test_security_assurance.py` |
### Part II: Models and Infrastructure

| Ch | Title | Code Workspace | Listings | Verified Tests |
|---|---|---|---|---|
| 05 | Classical Machine Learning and MLOps | [`chapters/ch05`](chapters/ch05/) | 2 | `test_credit.py`, `test_credit_safe_format.py` |
| 06 | Foundation Models, Fine-Tuning and Model Adaptation | [`chapters/ch06`](chapters/ch06/) | 1 | `test_adapt.py` |
| 07 | GPU, TPU and Scalable Model Serving | [`chapters/ch07`](chapters/ch07/) | 1 | `test_serving.py` |
| 08 | Model Portability, Sovereignty and Exit Strategies | [`chapters/ch08`](chapters/ch08/) | 3 | `test_adapt.py`, `test_signed_admission.py` |
### Part III: Agent Engineering

| Ch | Title | Code Workspace | Listings | Verified Tests |
|---|---|---|---|---|
| 09 | ADK, LangGraph and Agent Architecture Patterns | [`chapters/ch09`](chapters/ch09/) | 9 | `test_agentsys.py`, `test_agentsys_static.py` |
| 10 | Context Engineering, Prompt Management and Structured Outputs | [`chapters/ch10`](chapters/ch10/) | 16 | `test_ctx.py` |
| 11 | Agent Runtime, Sessions, Memory and State | [`chapters/ch11`](chapters/ch11/) | 14 | `test_agentsys.py` |
| 12 | Tools, MCP and Enterprise System Integration | [`chapters/ch12`](chapters/ch12/) | 9 | `test_agentsys_arms.py` |
| 13 | A2A, Multi-Agent Systems and Distributed Orchestration | [`chapters/ch13`](chapters/ch13/) | 10 | `test_agentsys_arms.py`, `test_agentsys.py` |
| 14 | Bounded Autonomy, Human Approval and Transaction Safety | [`chapters/ch14`](chapters/ch14/) | 4 | `test_agentsys.py`, `test_halcyon_e2e.py` |
### Part IV: Enterprise Intelligence

| Ch | Title | Code Workspace | Listings | Verified Tests |
|---|---|---|---|---|
| 15 | RAG, Agent Search and Vector Retrieval | [`chapters/ch15`](chapters/ch15/) | 8 | `test_dataeng.py`, `test_voice_media_retrieval.py` |
| 16 | Knowledge Graphs, Ontologies and GraphRAG | [`chapters/ch16`](chapters/ch16/) | 1 | `test_kg.py` |
| 17 | Document AI, Multimodal Intelligence and Computer Use | [`chapters/ch17`](chapters/ch17/) | 5 | `test_voice_media_retrieval.py`, `test_dataeng.py` |
| 18 | Voice AI and Customer Experience Agents | [`chapters/ch18`](chapters/ch18/) | 7 | `test_voice.py`, `test_voice_assurance.py`, `test_voice_delivery.py`, `test_voice_stream_guard.py` |
| 19 | Analytical Agents, BigQuery and Governed Text-to-SQL | [`chapters/ch19`](chapters/ch19/) | 3 | `test_cfo_analytics.py`, `test_cfo_close_control.py` |
### Part V: Enterprise Platform and Assurance

| Ch | Title | Code Workspace | Listings | Verified Tests |
|---|---|---|---|---|
| 20 | The Enterprise Agent Platform, Gateway, Registry and Multi-Tenancy | [`chapters/ch20`](chapters/ch20/) | 6 | `test_platform_fabric.py`, `test_platform_assurance.py` |
| 21 | Security, Privacy, Model Armor and AI Red Teaming | [`chapters/ch21`](chapters/ch21/) | 7 | `test_security_assurance.py`, `test_signed_admission.py` |
| 22 | Evaluation Science, Agent Simulation and Shadow Deployments | [`chapters/ch22`](chapters/ch22/) | 9 | `test_evalscience_integrated.py`, `test_evalscience_paired.py` |
| 23 | Observability, SRE and Disaster Recovery | [`chapters/ch23`](chapters/ch23/) | 8 | `test_sre_operations.py`, `test_sre_recovery.py`, `test_sre_restore.py` |
| 24 | DevSecOps, Infrastructure as Code and Release Engineering | [`chapters/ch24`](chapters/ch24/) | 1 | `test_signed_admission.py`, `test_platform_assurance.py` |
| 25 | FinOps, Performance and AI Unit Economics | [`chapters/ch25`](chapters/ch25/) | 2 | `test_finops_c238.py`, `test_finops_c239.py` |
| 26 | Model Risk, Responsible AI and Global Regulatory Compliance | [`chapters/ch26`](chapters/ch26/) | 3 | `test_governance_c236.py`, `test_governance_c237.py` |
### Part VI: Adoption and Professional Mastery

| Ch | Title | Code Workspace | Listings | Verified Tests |
|---|---|---|---|---|
| 27 | Gemini Enterprise, Workspace and Citizen Development | [`chapters/ch27`](chapters/ch27/) | 5 | `test_enterprise_c240.py`, `test_enterprise_c241.py` |
| 28 | AI Adoption, Portfolio Management and Operating Models | [`chapters/ch28`](chapters/ch28/) | 2 | `test_enterprise_c240.py`, `test_enterprise_c241.py` |
| 29 | The Complete Production Capstone: Halcyon | [`chapters/ch29`](chapters/ch29/) | 5 | `test_halcyon_e2e.py` |
| 30 | Architecture Anti-Patterns, Professional Mastery and Future Directions | [`chapters/ch30`](chapters/ch30/) | 4 | `test_halcyon_e2e.py`, `test_platform_assurance.py` |


---

## Safety and Synthetic Data Notice

Halcyon Bank, Fernhill Building Society, their staff, customer portfolios and operational figures are synthetic and invented for teaching purposes. No live credentials, customer data or production project identifiers are included in this repository. Terraform configurations are designed for validation and planning before any enterprise deployment.

## Licence

Companion source code is released under the [MIT Licence](LICENSE). Book text and figures remain © Rajesh Ranjan Mahapatra.
