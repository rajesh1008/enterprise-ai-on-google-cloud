def merge_lead_times(reports: dict, require_same_definition=True):
    defs = {name: r["definition"] for name, r in reports.items()}
    if require_same_definition and len(set(defs.values())) > 1:
        raise DefinitionMismatch(
            f"lead time submitted under different definitions: {defs}")
    ...
