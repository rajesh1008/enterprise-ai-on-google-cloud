class Boundary(BaseAgent):
    async def _run_async_impl(self, ctx):
        st = ctx.session.state
        raw = st.get("letter_raw")
        payload = envelope(st["case_id"],
                           raw if isinstance(raw, dict) else {}, "1.1.0")
        obj, ev = validate(payload, "1.1.0",
                           producer="letter_reader", consumer="boundary")
        delta = ({"letter_fields": obj.model_dump(mode="json")}
                 if obj else {"quarantine": ev})
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    actions=EventActions(state_delta=delta))

def flow() -> SequentialAgent:
    reader = LlmAgent(name="letter_reader", model=build_model(),
                      instruction=INSTRUCTION, include_contents="none",
                      output_schema=ModelLetterV1_1, output_key="letter_raw")
    return SequentialAgent(name="letter_flow", sub_agents=[
        reader, Boundary(name="boundary"), Chooser(name="chooser")])
