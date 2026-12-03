# gcplab/a2a_flow/lab.py (excerpt): one hop. The hop token rides in the Authorization header,
# set per request by an httpx hook; the hand-off record rides in a data part.
async def send(client, data: dict, token: str) -> dict:
    TOKEN.set(token)
    msg = Message(message_id=f"m-{time.time_ns()}", role=Role.ROLE_USER, parts=[new_data_part(data)])
    out = {"state": None, "data": None, "text": None}
    async for ev in client.send_message(SendMessageRequest(message=msg)):
        task = json_format.MessageToDict(ev).get("task") or {}
        out["state"] = (task.get("status") or {}).get("state")
        for a in task.get("artifacts") or []:
            for p in a.get("parts") or []:
                if "data" in p:
                    out["data"] = p["data"]
    return out
