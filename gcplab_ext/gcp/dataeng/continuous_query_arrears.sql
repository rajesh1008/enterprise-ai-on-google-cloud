-- STATIC (never run). BigQuery continuous query: push accounts that newly enter arrears to Pub/Sub for the
-- collections agent (Chapter 28). Requirements as documented on 1 December 2026: run as a service account,
-- an Enterprise or Enterprise Plus reservation with a CONTINUOUS assignment, APPENDS (GA; CHANGES is
-- Preview), a destination topic without a schema, and a single STRING or BYTES output column. APPENDS sees
-- only appended rows, so it reads the append-only change log the pipeline writes beside the silver table
-- (silver itself is maintained by MERGE). The message carries identifiers only, no balance.
EXPORT DATA
  OPTIONS (
    format = 'CLOUD_PUBSUB',
    uri = 'https://pubsub.googleapis.com/projects/PROJECT_ID/topics/hcb-arrears-changes'
  )
AS (
  SELECT
    TO_JSON_STRING(STRUCT(account_ref, event_id, commit_seq, 'entered_arrears' AS change)) AS message
  FROM APPENDS(TABLE `PROJECT_ID.silver.hcb_account_state_changes`, CURRENT_TIMESTAMP() - INTERVAL 10 MINUTE)
  WHERE in_arrears AND NOT previous_in_arrears
);
