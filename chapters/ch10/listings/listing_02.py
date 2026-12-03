def envelope(case_id: str, model_out: dict, version: str) -> dict:
    """Code adds the envelope; the model never writes it."""
    return {"contract": "halcyon.letter_fields", "version": version,
            "case_id": case_id, **model_out}
