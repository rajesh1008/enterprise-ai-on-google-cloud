async for ev in runner.run_async(user_id="cost-probe", session_id=s.id,
                                 new_message=msg):
    um = getattr(ev, "usage_metadata", None)
    if um:
        calls += 1
        use["input"] += um.prompt_token_count or 0
        use["output"] += um.candidates_token_count or 0
        use["thoughts"] += getattr(um, "thoughts_token_count", None) or 0
billed_out = use["output"] + use["thoughts"]      # reasoning tokens bill as output
cost = (use["input"] / 1e6 * PRICE["input_per_mtok_usd"]
        + billed_out / 1e6 * PRICE["output_per_mtok_usd"])
