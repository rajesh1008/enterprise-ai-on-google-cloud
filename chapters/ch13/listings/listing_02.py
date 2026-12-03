# gcplab/a2a_flow/agents.py (excerpt): every agent creates its task first, checks the hop token,
# then works, and ends in exactly one state.
async def execute(self, context, event_queue):
    t = context.current_task or new_task_from_user_message(context.message)
    if not context.current_task:
        await event_queue.enqueue_event(t)                # the task must exist before any status update
    up = TaskUpdater(event_queue, t.id, t.context_id)
    data = (get_data_parts(context.message.parts) or [{}])[0]
    try:
        tok = identity.verify(AUTH.get(), self.name, SKILL_SCOPE[self.skill], data.get("case_id"))
    except Exception as e:
        await up.requires_auth(message=new_text_message(f"auth: {e}"))   # AUTH_REQUIRED, an interrupted state
        return
    await up.start_work()                                  # WORKING
    state, out = await self.handle(data, tok)
    if state == "completed":
        await up.add_artifact([new_data_part(out)], name=self.skill)
        await up.complete()                                # COMPLETED, terminal
    else:
        await up.reject(message=new_text_message(json.dumps(out)))         # REJECTED, terminal
