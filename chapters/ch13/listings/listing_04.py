# gcplab/a2a_flow/agents.py (excerpt): the strict chooser validates against the version it needs.
# The tolerant chooser, shown for contrast, defaults what is missing. Halcyon does not deploy it.
if self.strict:
    obj, ev = validate(payload, "1.1.0", producer="letter-reader", consumer=self.name)
    if obj is None:
        return "rejected", {"error": "contract halcyon.letter_fields 1.1.0 required",
                            "got_version": payload.get("version")}
    need, nt = obj.accessibility_need, obj.notice_type
else:  # tolerant consumer: takes whatever arrives, defaults what is missing
    need = payload.get("accessibility_need", "none")
    nt = payload.get("notice_type", "unclear")
