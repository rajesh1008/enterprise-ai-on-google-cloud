async def run_case(case_id: str, be=None) -> dict:
    be = be or backend()
    history = be.first(f"Process case {case_id}.")
    events, usage, calls = [], {"input": 0, "output": 0, "thoughts": 0}, 0
    while calls < MAX_MODEL_CALLS:
        turn = await be.step(history)
        calls += 1
        for k in usage:
            usage[k] += turn.usage.get(k, 0)
        if not turn.calls:
            if turn.text:
                events.append({"text": turn.text})
            break
        results = []
        for cid, name, args in turn.calls:
            events.append({"call": name, "args": args})
            res = call_tool(name, args)
            events.append({"response": name, "result": res})
            results.append(((cid, name, args), res))
        history = be.append(history, turn, results)
    return {"case_id": case_id, "recorded": RECORDED.get(case_id), "events": events,
            "usage": {"model_calls": calls, **usage}}
