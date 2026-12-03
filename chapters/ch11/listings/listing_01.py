import agentplatform

client = agentplatform.Client(project=PROJECT, location="us-central1")

client.runtimes        # create, update, get, list, delete; revisions
client.sessions        # create, get, list, delete; events
client.memory_banks    # create, get, list, delete; memories, revisions
client.sandboxes       # code execution environments
