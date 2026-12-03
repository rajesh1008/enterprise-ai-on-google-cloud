"""An in-memory at-least-once broker. A message stays outstanding until it is
acknowledged; an unacknowledged message is redelivered with the SAME message id.
A publisher retry is a NEW publication with a new broker id but the same
payload, as with a real publisher that retries after a lost response."""
from __future__ import annotations
from collections import deque


class Broker:
    def __init__(self):
        self.queue = deque()
        self.outstanding = {}
        self.next_id = 0
        self.published = 0
        self.deliveries = 0

    def publish(self, topic: str, payload: dict, msg_id: str):
        self.next_id += 1
        self.published += 1
        self.queue.append({"broker_id": self.next_id, "msg_id": msg_id, "topic": topic, "payload": payload})

    def pull(self):
        if not self.queue:
            return None
        m = self.queue.popleft()
        self.outstanding[m["broker_id"]] = m
        self.deliveries += 1
        return m

    def ack(self, m):
        self.outstanding.pop(m["broker_id"], None)

    def expire(self):
        """Acknowledgement deadline passes: every outstanding message is redelivered."""
        for bid in sorted(self.outstanding):
            self.queue.append(self.outstanding[bid])
        self.outstanding.clear()
