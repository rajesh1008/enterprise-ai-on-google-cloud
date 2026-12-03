-- Answers that used LEN-08 after it was withdrawn (BigQuery over the answer log)
SELECT a.answer_id, a.user_group, a.asked_at, c.chunk_key
FROM answers a, UNNEST(a.cited_chunks) AS c
JOIN registry_changes r
  ON r.doc_version = REGEXP_EXTRACT(c.chunk_key, r'^([^#]+)')
WHERE r.doc_version = 'LEN-08@1.0'
  AND r.new_status = 'withdrawn'
  AND a.asked_at > r.changed_at
ORDER BY a.asked_at;
