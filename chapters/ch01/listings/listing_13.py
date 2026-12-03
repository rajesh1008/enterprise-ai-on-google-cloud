client = vertexai.Client(project=project, location="us-central1")
remote = client.agent_engines.create(config={
    "display_name": "hello-halcyon-ch01",
    "source_packages": ["hello_app.py", "requirements.txt"],
    "entrypoint_module": "hello_app", "entrypoint_object": "app",
    "requirements_file": "requirements.txt",
    "class_methods": class_methods,          # generated from AdkApp.register_operations()
    "env_vars": {"GCPLAB_RUNTIME_REGION": "us-central1", "GCPLAB_GEMINI_LOCATION": "global"},
})
for event in remote.stream_query(user_id="reader",
                                 message="Hello. Where are you running, and under what controls?"):
    ...
client.agent_engines.delete(name=remote.api_resource.name, force=True)
