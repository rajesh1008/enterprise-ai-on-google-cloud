# Plan only: Agent Registry API is not enabled in the book's sandbox.
gcloud agent-registry services create halcyon-cases \
  --location=europe-west2 \
  --display-name="Halcyon cases (owner: Case management)" \
  --mcp-server-spec-type=tool-spec \
  --mcp-server-spec-content=@toolspec-halcyon-cases.json   # what tools/list returns, under 10 KB
