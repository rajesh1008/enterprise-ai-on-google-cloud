"""SQLite event store with optimistic concurrency, a transactional outbox and an
inbox (processed-message) table. Standard library only.

append() writes the events of one stream and any outbox messages in ONE
transaction, guarded by the expected stream version. That is the whole trick of
the outbox: the state change and the intent to publish commit together or not at
all.
"""
from __future__ import annotations
import json
import sqlite3


class ConcurrencyError(Exception):
    pass


SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
  stream TEXT NOT NULL, version INTEGER NOT NULL, type TEXT NOT NULL,
  schema INTEGER NOT NULL DEFAULT 1, data TEXT NOT NULL, at REAL NOT NULL,
  PRIMARY KEY(stream, version));
CREATE TABLE IF NOT EXISTS outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, msg_id TEXT UNIQUE NOT NULL, topic TEXT NOT NULL,
  payload TEXT NOT NULL, published INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS inbox(
  consumer TEXT NOT NULL, msg_id TEXT NOT NULL, PRIMARY KEY(consumer, msg_id));
CREATE TABLE IF NOT EXISTS docs(
  id TEXT PRIMARY KEY, body TEXT NOT NULL, version INTEGER NOT NULL, fence INTEGER NOT NULL DEFAULT 0);
"""


class EventStore:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript(SCHEMA)

    # ---- events -------------------------------------------------------
    def version(self, stream: str) -> int:
        r = self.db.execute("SELECT MAX(version) FROM events WHERE stream=?", (stream,)).fetchone()
        return r[0] or 0

    def append(self, stream: str, expected: int, events: list[tuple[str, dict]],
               outbox: list[tuple[str, str, dict]] = (), at: float = 0.0, schema: int = 1) -> int:
        """Append events if the stream is at `expected`; also enqueue outbox
        messages (msg_id, topic, payload). Returns the new version."""
        cur = self.db.cursor()
        cur.execute("BEGIN IMMEDIATE")
        try:
            v = cur.execute("SELECT MAX(version) FROM events WHERE stream=?", (stream,)).fetchone()[0] or 0
            if v != expected:
                raise ConcurrencyError(f"{stream}: expected {expected}, found {v}")
            for i, (etype, data) in enumerate(events, start=1):
                cur.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                            (stream, v + i, etype, schema, json.dumps(data, sort_keys=True), at))
            for msg_id, topic, payload in outbox:
                cur.execute("INSERT INTO outbox(msg_id, topic, payload) VALUES(?,?,?)",
                            (msg_id, topic, json.dumps(payload, sort_keys=True)))
            cur.execute("COMMIT")
            return v + len(events)
        except Exception:
            cur.execute("ROLLBACK")
            raise

    def read(self, stream: str, upto_version: int | None = None, upcasters=None):
        q = "SELECT version, type, schema, data, at FROM events WHERE stream=?"
        args = [stream]
        if upto_version is not None:
            q += " AND version<=?"
            args.append(upto_version)
        out = []
        for version, etype, schema, data, at in self.db.execute(q + " ORDER BY version", args):
            d = json.loads(data)
            if upcasters:
                while (etype, schema) in upcasters:
                    etype, schema, d = upcasters[(etype, schema)](d)
            out.append({"version": version, "type": etype, "schema": schema, "data": d, "at": at})
        return out

    def streams(self, prefix: str = ""):
        return [r[0] for r in self.db.execute(
            "SELECT DISTINCT stream FROM events WHERE stream LIKE ? ORDER BY stream", (prefix + "%",))]

    # ---- outbox -------------------------------------------------------
    def pending(self, limit: int = 100):
        return list(self.db.execute(
            "SELECT id, msg_id, topic, payload FROM outbox WHERE published=0 ORDER BY id LIMIT ?", (limit,)))

    def mark_published(self, row_id: int):
        self.db.execute("UPDATE outbox SET published=1 WHERE id=?", (row_id,))

    # ---- inbox --------------------------------------------------------
    def seen(self, consumer: str, msg_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM inbox WHERE consumer=? AND msg_id=?",
                               (consumer, msg_id)).fetchone() is not None

    def remember(self, consumer: str, msg_id: str):
        self.db.execute("INSERT OR IGNORE INTO inbox VALUES(?,?)", (consumer, msg_id))

    # ---- documents with versions and fencing (E2) ---------------------
    def doc_get(self, doc_id: str):
        r = self.db.execute("SELECT body, version, fence FROM docs WHERE id=?", (doc_id,)).fetchone()
        return (json.loads(r[0]), r[1], r[2]) if r else (None, 0, 0)

    def doc_put(self, doc_id: str, body: dict, expected: int | None = None, fence: int | None = None) -> bool:
        """Blind write if expected is None; compare-and-set on version otherwise.
        If `fence` is given, the write is refused when a higher token has been seen."""
        cur = self.db.cursor()
        cur.execute("BEGIN IMMEDIATE")
        r = cur.execute("SELECT version, fence FROM docs WHERE id=?", (doc_id,)).fetchone()
        v, f = (r if r else (0, 0))
        if expected is not None and v != expected:
            cur.execute("ROLLBACK")
            return False
        if fence is not None and fence < f:
            cur.execute("ROLLBACK")
            return False
        nf = max(f, fence or 0)
        cur.execute("INSERT OR REPLACE INTO docs VALUES(?,?,?,?)",
                    (doc_id, json.dumps(body, sort_keys=True), v + 1, nf))
        cur.execute("COMMIT")
        return True
