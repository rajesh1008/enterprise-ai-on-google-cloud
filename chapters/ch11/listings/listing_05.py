for s in client.sessions.list(name=remote.api_resource.name):
    print(s.name, s.user_id)
