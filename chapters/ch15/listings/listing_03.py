def search_procedures(query: str, tool_context: ToolContext) -> dict:
    """Search financial crime procedures the current user may read.
    Returns up to five passages with document id, version and hash."""
    groups = tool_context.state["user_groups"]   # session-scoped; written by the platform at session start; no tool writes it
    q = embed_query(query)                                 # text-multilingual-embedding-002, europe-west2
    hits = endpoint.find_neighbors(
        deployed_index_id=DEPLOYED, queries=[q], num_neighbors=5,
        filter=[Namespace("group", groups, []), Namespace("status", ["current"], [])])
    return {"passages": [fetch_passage(n.id) for n in hits[0]], "groups_applied": groups}
