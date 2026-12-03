beta = agentplatform.Client(project=PROJECT, location="us-central1",
                            http_options={"api_version": "v1beta1"})
beta.runtimes.update(name=NAME, config={"traffic_config": {
    "traffic_split_manual": {"targets": [
        {"runtime_revision_name": f"{NAME}/runtimeRevisions/1", "percent": 90},
        {"runtime_revision_name": f"{NAME}/runtimeRevisions/2", "percent": 10}]}}})
