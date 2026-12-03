# gcplab/kyc/tools.py (excerpt). The docstring becomes the description the model reads.
DECLARED_WRITES = {"get_application": {"app_id"}, "check_documents": {"doc_check"},
                   "record_intake": {"intake_record"}}

def check_documents(app_id: str, tool_context: ToolContext) -> dict:
    """Run the bank's deterministic document rules (identity document in date, proof of address under
    three months old, family names match) for one application and return every finding with its rule id."""
    app = rules.APPS.get(app_id)
    if app is None:
        return {"error": f"no application {app_id}"}
    result = rules.check(app)
    tool_context.state["doc_check"] = result
    return result
