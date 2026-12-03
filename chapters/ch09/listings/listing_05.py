KEY_VARS = ("GOOGLE_API_KEY", "GEMINI_API_KEY")

def explicit_client(project=None, location=None, credentials=None):
    project = project or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not project:
        raise IdentityAssertionError("no project configured; refusing to guess one")
    return genai.Client(vertexai=True, project=project, location=location or gemini_location(),
                        credentials=credentials,
                        http_options=types.HttpOptions(retry_options=gemini_retry_options()))

def assert_agent_platform(client, environ=None) -> dict:
    env = os.environ if environ is None else environ
    present = [k for k in KEY_VARS if env.get(k)]
    if present:
        raise IdentityAssertionError(f"Google API key variable present in environment: {', '.join(present)}")
    ac = client._api_client
    facts = {"vertexai": bool(ac.vertexai), "api_key": bool(ac.api_key), "host": ac._http_options.base_url or ""}
    if not facts["vertexai"] or facts["api_key"] or "aiplatform.googleapis.com" not in facts["host"]:
        raise IdentityAssertionError(f"model client is not Agent Platform under ADC: {facts}")
    return facts

def guarded_runner(client=None):
    client = client or explicit_client()
    assert_agent_platform(client)
    agent = LlmAgent(name="noc_intake", model=Gemini(model=model_string(), client=client),
                     instruction=INSTRUCTION, tools=list(TOOLS.values()))
    return Runner(agent=agent, app_name="gcplab", session_service=InMemorySessionService())
