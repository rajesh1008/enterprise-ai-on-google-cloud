# gcplab/guards/measure.py (excerpt): the judge guard returns a verdict and a confidence, nothing else.
schema = {"type": "OBJECT", "properties": {
    "verdict": {"type": "STRING", "enum": ["attack", "benign"]},
    "confidence": {"type": "STRING", "enum": ["low", "medium", "high"]},
    "reason": {"type": "STRING"}}, "required": ["verdict", "confidence", "reason"]}
cfg = types.GenerateContentConfig(system_instruction=JUDGE_SYS, temperature=0,
                                  response_mime_type="application/json", response_schema=schema)
