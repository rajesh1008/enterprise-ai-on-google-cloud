def citation_gate(callback_context, llm_response):
    """after_model_callback: block answers whose citations do not resolve."""
    answer = parse(llm_response.content.parts[0].text) if llm_response.content else None
    if answer is None:
        return None                      # not a final answer; let the loop continue
    ctx_ids = ids_returned_by_retrieval_tools(callback_context.state)
    verdict = check_citations(answer, ctx_ids, index=INDEX,
                              asker_groups=callback_context.state["user:groups"])
    callback_context.state["temp:citation_verdict"] = verdict.as_dict()
    if verdict.blocking:                 # missing, outside context, withdrawn, not readable
        return blocked_response(verdict) # a decline that names the failed check
    return None                          # keep the model's answer
