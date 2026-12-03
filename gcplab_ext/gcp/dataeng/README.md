# gcp/dataeng — static artefacts for Chapter 3A (need a Google Cloud project; never applied)

| File | What it is | Checked how |
|---|---|---|
| `terraform/*.tf` | Pub/Sub (schema'd topic, dead-letter topic, BigQuery subscription with metadata), BigQuery datasets with CMEK, policy-tag taxonomy and masking policies, silver table with policy tags, Dataflow Flex Template job, Knowledge Catalog data-quality scan, lakehouse bucket and connection | `terraform fmt` and `terraform validate` (Terraform 1.17.2, providers google and google-beta 8.12.0) on 1 December 2026. **No plan, no apply, no credentials.** |
| `custrec_event.avsc` | Avro schema of the CDC event | parsed by the lab tests |
| `silver_hcb_account_state.schema.json.tftpl` | BigQuery schema with policy tags | tests check tags match the data contract |
| `continuous_query_arrears.sql` | Continuous query exporting arrears changes to Pub/Sub | read only; never run |
| `iceberg_archive.sql` | Iceberg managed table DDL | read only; never run |
| `row_access_and_reconciliation.sql` | Row access policy and reconciliation table | read only; never run |
| `features_point_in_time.sql` | `ML.ENTITY_FEATURES_AT_TIME` training-set query | read only; never run |
| `cdc_options.md` | Why Datastream cannot read HCB directly, and the options | documentation note |

Region is pinned to `europe-west2`. Replace `PROJECT_ID`. Service-account keys are never created.
