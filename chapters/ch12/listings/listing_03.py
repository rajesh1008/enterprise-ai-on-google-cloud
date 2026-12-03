# gcplab/mcp_servers/lab.py (abridged): one toolset per server, one token per server
for name, port in PORTS[injected].items():
    tok = auth.mint(agent="s01_intake", on_behalf_of=f"ops-queue/{run_id}", scopes=scopes, audience=name)
    toolsets.append(McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=f"http://{HOST}:{port}/mcp", headers={"Authorization": f"Bearer {tok}"}, timeout=30.0),
        tool_filter=lambda tool, ctx=None: tool.name not in blocked))
agent = LlmAgent(name="s01_intake", model=model, instruction=INSTR, tools=toolsets)
