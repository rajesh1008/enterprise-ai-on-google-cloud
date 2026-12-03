def validate(payload, expected_version, *, producer, consumer):
    cls = CONTRACTS[expected_version]
    try:
        return cls.model_validate(payload), None
    except ValidationError as e:
        return None, {"event": "handoff.validation_failed",
            "contract": "halcyon.letter_fields",
            "expected_version": expected_version,
            "received_version": payload.get("version"),
            "case_id": payload.get("case_id"),
            "producer": producer, "consumer": consumer,
            "errors": [{"loc": ".".join(map(str, x["loc"])),
                        "type": x["type"]} for x in e.errors()],
            "payload_sha256": sha256_of(payload)[:16],
            "action": "quarantine"}
