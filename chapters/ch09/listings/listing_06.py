# gcplab/kyc/agent.py (excerpt): the workflow design. Only notes_reader calls a model.
class DocCheckAgent(BaseAgent):
    """Deterministic: no model. Writes doc_check and the notes into state through an event."""
    async def _run_async_impl(self, ctx):
        app = rules.APPS[ctx.session.state["app_id"]]
        result = rules.check(app)
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    actions=EventActions(state_delta={"doc_check": result,
                                                      "application_notes": app["notes"]}))

notes = LlmAgent(name="notes_reader", model=build_model(), instruction=NOTES_INSTRUCTION,
                 include_contents="none", output_schema=NotesFlags, output_key="notes_flags")

workflow = SequentialAgent(name="kyc_workflow",
                           sub_agents=[DocCheckAgent(name="doc_check"), notes, RouteAgent(name="router")])
