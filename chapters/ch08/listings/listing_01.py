CODE = ["frameworks/adk_intake.py", "frameworks/contract.py", "agents/intake_agent.py",
        "agents/schemas.py", "config.py"]
CONFIGS = {"A": {"GCPLAB_MODEL": "gemini-3.1-flash-lite", "GOOGLE_CLOUD_LOCATION": "global"},
           "B": {"GCPLAB_MODEL": "gemini-3.5-flash", "GOOGLE_CLOUD_LOCATION": "europe-west2"}}

async def main(injected: bool):
    instruction = INSTRUCTION + (TUNED_SUFFIX if injected else "")
    h_before = code_hash()
    pa, ra = await run_config("A", instruction)
    h_mid = code_hash()
    pb, rb = await run_config("B", instruction)
    agree = sum(1 for c in CASES if pa[c] == pb[c])
    lo_a, hi_a = ra["wilson95"]; lo_b, hi_b = rb["wilson95"]
    checks = {
        "P1 code identical between A and B": h_before == h_mid == code_hash(),
        "P2 B has no severe errors": not rb["severe_errors"],
        "P3 B accuracy interval overlaps A": lo_b <= hi_a and lo_a <= hi_b,
        "P4 agreement A vs B at least 46/52": agree >= 46,
        "P5 cost and latency recorded": all(x["cost_usd_per_notice_median"] is not None for x in (ra, rb)),
    }
