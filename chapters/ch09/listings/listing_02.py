class IntakeState(TypedDict):
    history: list
    events: Annotated[list, operator.add]
    usage: dict
    model_calls: int
    pending: Any


def build_graph(be=None):
    be = be or backend()

    async def model(state: IntakeState):
        turn = await be.step(state["history"])
        u = {k: state["usage"].get(k, 0) + turn.usage.get(k, 0) for k in ("input", "output", "thoughts")}
        ev = [{"call": n, "args": a} for _, n, a in turn.calls] or ([{"text": turn.text}] if turn.text else [])
        return {"pending": turn, "usage": u, "model_calls": state["model_calls"] + 1, "events": ev}

    def tools(state: IntakeState):
        turn = state["pending"]
        results = [((cid, n, a), call_tool(n, a)) for cid, n, a in turn.calls]
        return {"history": be.append(state["history"], turn, results), "pending": None,
                "events": [{"response": n, "result": r} for (_, n, _), r in results]}

    def route(state: IntakeState):
        if state["pending"].calls and state["model_calls"] < MAX_MODEL_CALLS:
            return "tools"
        return END

    g = StateGraph(IntakeState)
    g.add_node("model", model)
    g.add_node("tools", tools)
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, ["tools", END])
    g.add_edge("tools", "model")
    return g.compile(), be
