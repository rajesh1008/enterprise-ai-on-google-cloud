-- STATIC (never run). Long-history archive as an Iceberg managed table in BigQuery; data in Halcyon's
-- London bucket via the hcb-lakehouse connection (lakehouse.tf). Column-level security, row-level security
-- and masking apply as on standard tables. Not supported (documented): managed disaster recovery,
-- fail-safe, authorized views, the CHANGES function; one concurrent mutating DML statement per table.
CREATE TABLE `PROJECT_ID.gold.hcb_account_state_history` (
  business_date DATE NOT NULL,
  account_ref STRING NOT NULL,
  status STRING NOT NULL,
  in_arrears BOOL NOT NULL,
  balance_pence INT64 NOT NULL,
  commit_seq INT64 NOT NULL,
  contract_version STRING NOT NULL
)
CLUSTER BY account_ref
WITH CONNECTION `PROJECT_ID.europe-west2.hcb-lakehouse`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://PROJECT_ID-hcb-lakehouse/hcb_account_state_history'
);
