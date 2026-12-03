# Analytical store: bronze (as received), silver (current state), gold (aggregates), ops (dead letters).
locals {
  datasets = {
    bronze = "Raw CDC events exactly as delivered (at-least-once, with Pub/Sub metadata)."
    silver = "Contracted current state, one row per open account."
    gold   = "Reconciled aggregates by product and business date."
    ops    = "Dead letters, quarantine, reconciliation results and lineage copies."
  }
}

resource "google_bigquery_dataset" "bronze" {
  dataset_id  = "bronze"
  location    = var.region
  description = local.datasets["bronze"]
  default_encryption_configuration { kms_key_name = var.kms_key }
}
resource "google_bigquery_dataset" "silver" {
  dataset_id  = "silver"
  location    = var.region
  description = local.datasets["silver"]
  default_encryption_configuration { kms_key_name = var.kms_key }
}
resource "google_bigquery_dataset" "gold" {
  dataset_id  = "gold"
  location    = var.region
  description = local.datasets["gold"]
  default_encryption_configuration { kms_key_name = var.kms_key }
}
resource "google_bigquery_dataset" "ops" {
  dataset_id  = "ops"
  location    = var.region
  description = local.datasets["ops"]
  default_encryption_configuration { kms_key_name = var.kms_key }
}

# Policy-tag taxonomy: regional, in the same region as the tables it protects.
resource "google_data_catalog_taxonomy" "hcb" {
  provider               = google-beta
  region                 = var.region
  display_name           = "hcb-data-classification"
  description            = "Column classification for HCB-derived tables (from the data contract's policyTag properties)."
  activated_policy_types = ["FINE_GRAINED_ACCESS_CONTROL"]
}

locals {
  tags = {
    "hcb.pii.direct"            = "Direct identifiers (surname)."
    "hcb.pii.indirect"          = "Indirect identifiers (account and customer numbers)."
    "hcb.financial"             = "Balances and arrears."
    "hcb.special.vulnerability" = "Vulnerability flags, recorded with consent."
  }
}

resource "google_data_catalog_policy_tag" "tag" {
  provider     = google-beta
  for_each     = local.tags
  taxonomy     = google_data_catalog_taxonomy.hcb.id
  display_name = each.key
  description  = each.value
}

# Dynamic masking: analysts see a SHA-256 of indirect identifiers and NULL for direct identifiers.
resource "google_bigquery_datapolicy_data_policy" "indirect_sha256" {
  location         = var.region
  data_policy_id   = "hcb_pii_indirect_sha256"
  policy_tag       = google_data_catalog_policy_tag.tag["hcb.pii.indirect"].name
  data_policy_type = "DATA_MASKING_POLICY"
  data_masking_policy { predefined_expression = "SHA256" }
}
resource "google_bigquery_datapolicy_data_policy" "direct_nullify" {
  location         = var.region
  data_policy_id   = "hcb_pii_direct_nullify"
  policy_tag       = google_data_catalog_policy_tag.tag["hcb.pii.direct"].name
  data_policy_type = "DATA_MASKING_POLICY"
  data_masking_policy { predefined_expression = "ALWAYS_NULL" }
}

resource "google_bigquery_table" "account_state" {
  dataset_id          = google_bigquery_dataset.silver.dataset_id
  table_id            = "hcb_account_state"
  deletion_protection = true
  clustering          = ["account_ref"]
  schema = templatefile("${path.module}/../silver_hcb_account_state.schema.json.tftpl", {
    tag_direct   = google_data_catalog_policy_tag.tag["hcb.pii.direct"].name
    tag_indirect = google_data_catalog_policy_tag.tag["hcb.pii.indirect"].name
    tag_fin      = google_data_catalog_policy_tag.tag["hcb.financial"].name
    tag_vuln     = google_data_catalog_policy_tag.tag["hcb.special.vulnerability"].name
  })
}
