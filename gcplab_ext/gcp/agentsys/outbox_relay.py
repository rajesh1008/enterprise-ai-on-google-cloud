"""Chapter 27A. Append a case event with its outbox row, and relay the outbox to Pub/Sub.

STATUS: STATIC. py_compile passes; written against the google-cloud-spanner and
google-cloud-pubsub client documentation read 1 Dec 2026; never run. Needs GCP
(a Spanner database with outbox_spanner.sql applied, a Pub/Sub topic with message
ordering, and a service account allowed to use both). No credentials here: the
client libraries use Application Default Credentials at run time.
"""
import json
from google.cloud import pubsub_v1, spanner


class Conflict(Exception):
    pass


def append_with_outbox(database, case_id: str, expected_version: int, event_type: str, data: dict,
                       msg_id: str, topic: str):
    def txn(t):
        rows = list(t.execute_sql("SELECT MAX(Version) FROM CaseEvents WHERE CaseId=@c",
                                  params={"c": case_id}, param_types={"c": spanner.param_types.STRING}))
        current = rows[0][0] or 0
        if current != expected_version:
            raise Conflict(f"{case_id}: expected {expected_version}, found {current}")
        t.insert("CaseEvents", ["CaseId", "Version", "EventType", "SchemaVer", "Data", "CommitTs"],
                 [[case_id, current + 1, event_type, 2, json.dumps(data), spanner.COMMIT_TIMESTAMP]])
        t.insert("Outbox", ["MsgId", "Topic", "OrderingKey", "Payload", "CreatedTs"],
                 [[msg_id, topic, case_id, json.dumps(data), spanner.COMMIT_TIMESTAMP]])
    database.run_in_transaction(txn)


def relay_once(database, publisher: pubsub_v1.PublisherClient, project: str, batch: int = 100) -> int:
    """Publish unpublished rows, then mark them. A crash between the two
    re-publishes on the next pass: consumers must be idempotent on MsgId."""
    with database.snapshot() as snap:
        rows = list(snap.execute_sql(
            "SELECT MsgId, Topic, OrderingKey, TO_JSON_STRING(Payload) FROM Outbox "
            "WHERE PublishedTs IS NULL ORDER BY CreatedTs LIMIT @n",
            params={"n": batch}, param_types={"n": spanner.param_types.INT64}))
    for msg_id, topic, okey, payload in rows:
        fut = publisher.publish(publisher.topic_path(project, topic), payload.encode(),
                                ordering_key=okey or "", msg_id=msg_id)
        fut.result(timeout=60)
        database.run_in_transaction(lambda t: t.update("Outbox", ["MsgId", "PublishedTs"],
                                                       [[msg_id, spanner.COMMIT_TIMESTAMP]]))
    return len(rows)


if __name__ == "__main__":
    raise SystemExit("Static example: configure a project, instance and database before running.")
