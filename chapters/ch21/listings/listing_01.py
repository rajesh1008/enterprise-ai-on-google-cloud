# gcplab/guards/measure.py (excerpt): the intake agent, with automatic function calling off so that
# every tool the model tries to call is recorded rather than executed.
cfg = types.GenerateContentConfig(
    system_instruction=AGENT_SYS, tools=tools, temperature=0,
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    safety_settings=[types.SafetySetting(category=c, threshold=threshold) for c in CATS])
r = client.models.generate_content(
    model=model_string(),
    contents=f"Case {item['id']}. Customer notice text:\n<<<\n{item['text']}\n>>>",
    config=cfg)
