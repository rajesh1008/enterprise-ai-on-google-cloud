bank = client.memory_banks.create(
    managed_semantic_memory_config={
        "generation_config": {"model": gen_model},       # gemini-3.1-flash-lite, global
        "ttl_config": {
            "default_ttl": f"{365 * 86400}s",
            "memory_revision_default_ttl": f"{30 * 86400}s"},
        "unstructured_memory_configs": [{
            "scope_keys": ["customer_key"],
            "memory_topics": [
                {"custom_memory_topic": {"label": "contact_preference",
                    "description": "How and when the customer prefers to be contacted (channel, time of day)."}},
                {"custom_memory_topic": {"label": "language_preference",
                    "description": "The language the customer prefers for letters and calls."}}]}]},
    config={"display_name": "ch17-policy"})
