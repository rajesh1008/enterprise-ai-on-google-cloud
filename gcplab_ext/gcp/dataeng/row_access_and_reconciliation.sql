-- STATIC (never run). Row-level security on the silver table and the reconciliation result table the
-- Knowledge Catalog SQL assertion reads.
CREATE ROW ACCESS POLICY collections_open_accounts
ON `PROJECT_ID.silver.hcb_account_state`
GRANT TO ('serviceAccount:collections-agent@PROJECT_ID.iam.gserviceaccount.com')
FILTER USING (status IN ('active', 'frozen'));

CREATE TABLE IF NOT EXISTS `PROJECT_ID.ops.hcb_reconciliation` (
  business_date DATE NOT NULL,
  product STRING NOT NULL,
  source_accounts INT64, target_accounts INT64,
  source_balance_pence INT64, target_balance_pence INT64,
  status STRING NOT NULL,            -- MATCH | BREAK_EXPLAINED | BREAK_UNEXPLAINED
  open_dead_letters INT64, quarantined_rows INT64, sequence_gaps INT64,
  contract_version STRING NOT NULL
)
PARTITION BY business_date;
