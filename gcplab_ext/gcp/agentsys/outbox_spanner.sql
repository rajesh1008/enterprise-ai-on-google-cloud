-- Chapter 27A. Case events and a transactional outbox in Spanner (GoogleSQL dialect).
-- STATUS: STATIC. Reviewed against Spanner DDL documentation read 1 Dec 2026; never applied. Needs GCP.
-- The case event and the outbox row are written in ONE read-write transaction (see outbox_relay.py).
CREATE TABLE CaseEvents (
  CaseId     STRING(16) NOT NULL,
  Version    INT64      NOT NULL,     -- optimistic concurrency: the writer supplies expected Version + 1
  EventType  STRING(64) NOT NULL,
  SchemaVer  INT64      NOT NULL,
  Data       JSON       NOT NULL,
  CommitTs   TIMESTAMP  NOT NULL OPTIONS (allow_commit_timestamp = true),
) PRIMARY KEY (CaseId, Version);

CREATE TABLE Outbox (
  MsgId      STRING(64) NOT NULL,     -- becomes the consumer's idempotency key
  Topic      STRING(128) NOT NULL,
  OrderingKey STRING(64),
  Payload    JSON       NOT NULL,
  CreatedTs  TIMESTAMP  NOT NULL OPTIONS (allow_commit_timestamp = true),
  PublishedTs TIMESTAMP,
) PRIMARY KEY (MsgId);

CREATE INDEX OutboxUnpublished ON Outbox (CreatedTs) WHERE PublishedTs IS NULL;
