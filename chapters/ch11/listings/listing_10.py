scope_filter = f'scope.customer_key="{ck}"'
dry = client.memory_banks.memories.purge(name=bank.name, filter=scope_filter, force=False,
                                         config={"wait_for_completion": True})   # dry run: count only
done = client.memory_banks.memories.purge(name=bank.name, filter=scope_filter, force=True,
                                          config={"wait_for_completion": True})
client.sessions.delete(name=session_name)
