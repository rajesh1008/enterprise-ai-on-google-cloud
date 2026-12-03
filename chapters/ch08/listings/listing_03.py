SCHEMA = """CREATE TABLE IF NOT EXISTS intake_record (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id TEXT NOT NULL,
  result_json TEXT NOT NULL,
  model TEXT NOT NULL, endpoint TEXT NOT NULL, framework TEXT NOT NULL, runtime TEXT NOT NULL,
  recorded_utc TEXT NOT NULL,
  prev_hash TEXT NOT NULL, row_hash TEXT NOT NULL UNIQUE)"""
GENESIS = "0" * 64
FIELDS = ("case_id", "result_json", "model", "endpoint", "framework", "runtime", "recorded_utc", "prev_hash")

def _hash(row: dict) -> str:
    return hashlib.sha256(json.dumps([row[f] for f in FIELDS], separators=(",", ":")).encode()).hexdigest()
