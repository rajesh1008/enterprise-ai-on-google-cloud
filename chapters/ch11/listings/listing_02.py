from agentplatform.frameworks import AdkApp
from gcplab.runtime import agents

s02_app = AdkApp(agent=agents.s02_agent())

remote = client.runtimes.create(agent=None, config={
    "display_name": "ch16-s02",
    "source_packages": FILES + ["runtime_app.py", "requirements.txt"],
    "entrypoint_module": "runtime_app",
    "entrypoint_object": "s02_app",
    "requirements_file": "requirements.txt",
    "class_methods": class_methods,          # generated from s02_app
    "agent_framework": "google-adk",
    "python_version": "3.12",
    "env_vars": {"GCPLAB_MODEL": "gemini-3.1-flash-lite",
                 "GCPLAB_GEMINI_LOCATION": "global",
                 "GCPLAB_REVISION_TAG": "r1"},
    "min_instances": 1, "max_instances": 4, "container_concurrency": 9,
    "labels": {"book": "enterprise-ai-gcp", "chapter": "ch16"},
})
