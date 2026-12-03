def redact(text, names=()):
    hits, kept = [], []
    for sent in re.split(r"(?<=[.!?])\s+", text or ""):
        v = violations(sent, names)
        if any(k in v for k in ("health_or_vulnerability", "financial_difficulty", "third_party",
                                "credential", "date_of_birth", "accessibility_need")):
            hits += v; continue                       # the whole sentence goes
        s = FORBIDDEN["account_number"].sub("[account]", sent)
        ...
        kept.append(s)
    return " ".join(kept).strip(), sorted(set(hits))
