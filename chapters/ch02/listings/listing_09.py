def record_reading(note_id, stage, uk_region, evidence_quote):
    try:
        r = Reading(note_id=note_id, stage=stage, uk_region=uk_region,
                    evidence_quote=evidence_quote)
    except ValidationError as e:
        return {"status": "rejected", "errors": [er["msg"] for er in e.errors()]}
    src = get_note(note_id).get("text", "")
    if r.evidence_quote.strip().strip('"').lower() not in src.lower():
        return {"status": "rejected",
                "errors": ["evidence_quote is not an exact quote from the excerpt"]}
    RECORDED[note_id] = r.model_dump()
    return {"status": "recorded"}
