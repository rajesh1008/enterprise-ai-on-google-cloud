client.memory_banks.memories.generate(
    name=bank.name,
    direct_contents_source={"events": events},           # the redacted turns, for the policy bank
    scope={"customer_key": P.customer_key(cid)},          # CK- + 16 hex, never a name or account
    config={"wait_for_completion": True,
            "metadata": {"case_id": {"string_value": case_id}}})
