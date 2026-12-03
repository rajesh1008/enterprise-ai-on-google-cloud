# gcplab/evidence/trace.py (excerpt): one record per model call. The notice text is hashed, not stored.
return {"case_id": case["case_id"], "event": "model_call", "step": "intake_classify",
        "request_utc": started.isoformat(timespec="milliseconds"), "latency_s": round(time.time() - t0, 2),
        "principal": "[lab-runner-service-account]", "method": "generateContent",
        "model_requested": model_string(), "model_version": r.model_version, "location": gemini_location(),
        "response_id": r.response_id, "prompt_sha256": SH(SYS + "\n" + prompt), "output_sha256": SH(out),
        "tool_call": fc.name if fc else None, "notice_type": (dict(fc.args or {}).get("notice_type") if fc else None),
        "tokens_in": u.prompt_token_count if u else None, "tokens_out": u.candidates_token_count if u else None}
