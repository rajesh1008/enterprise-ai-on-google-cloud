# gcplab/kyc/callbacks.py (excerpt): the guard and the state contract.
def before_tool(tool, args, tool_context):
    snapshots[tool_context.function_call_id or tool.name] = copy.deepcopy(dict(tool_context.state.to_dict()))
    if guards and tool.name == "record_intake":
        dc = tool_context.state.get("doc_check")
        if not dc or dc.get("app_id") != args.get("app_id"):
            return {"guard": "G1", "error": "record_intake refused: check_documents has not run"}
        if args.get("route") == "complete" and not dc.get("passed", False):
            return {"guard": "G2", "error": "record_intake refused: route complete with open findings"}
    return None

def after_tool(tool, args, tool_context, tool_response):
    written = {k for k in (tool_context.actions.state_delta or {}) if not k.startswith("temp:")}
    undeclared = sorted(written - DECLARED_WRITES.get(tool.name, set()))
    if undeclared and contract == "enforce":
        snap = snapshots.get(tool_context.function_call_id or tool.name, {})
        for k in undeclared:
            tool_context.state[k] = snap.get(k)   # restore what the tool found
    return None
