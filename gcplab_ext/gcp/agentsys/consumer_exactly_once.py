"""Chapter 27A. A Pub/Sub pull consumer that refunds once per outbox message.

STATUS: STATIC. py_compile passes; never run. Needs GCP: a pull subscription with
exactly-once delivery enabled. Pub/Sub's exactly-once delivery is regional, pull
only, and does not remove publish-side duplicates (a publisher retry is a new
message id), so the ledger call still carries the outbox MsgId as its
idempotency key. Documentation read 1 Dec 2026.
"""
from concurrent.futures import TimeoutError as FutureTimeout
from google.cloud import pubsub_v1
from google.cloud.pubsub_v1.subscriber import exceptions as sub_exceptions


def refund(ledger_client, msg_id: str, payload: bytes):
    # The ledger API honours Idempotency-Key for 30 days (Halcyon's synthetic contract).
    return ledger_client.post("/refunds", headers={"Idempotency-Key": msg_id}, data=payload)


def run(project: str, subscription: str, ledger_client):
    sub = pubsub_v1.SubscriberClient()
    path = sub.subscription_path(project, subscription)

    def callback(message):
        msg_id = message.attributes.get("msg_id")
        if not msg_id:
            message.nack()          # a message without the outbox key goes to the dead-letter topic
            return
        refund(ledger_client, msg_id, message.data)
        try:
            message.ack_with_response().result()
        except sub_exceptions.AcknowledgeError:
            pass                    # it will be redelivered; the idempotency key makes that harmless

    future = sub.subscribe(path, callback=callback)
    try:
        future.result(timeout=300)
    except FutureTimeout:
        future.cancel()


if __name__ == "__main__":
    raise SystemExit("Static example: needs a project, a subscription and a ledger client.")
