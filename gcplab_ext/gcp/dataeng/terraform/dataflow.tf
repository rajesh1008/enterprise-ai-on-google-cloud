# The Beam pipeline from gcplab_ext/dataeng/pipeline.py, packaged as a Flex Template (packaging not shown).
resource "google_dataflow_flex_template_job" "hcb_cdc" {
  provider                = google-beta
  name                    = "hcb-custrec-cdc"
  region                  = var.region
  container_spec_gcs_path = var.template_gcs_path
  service_account_email   = google_service_account.pipeline.email
  kms_key_name            = var.kms_key
  ip_configuration        = "WORKER_IP_PRIVATE"
  enable_streaming_engine = true
  parameters = {
    subscription     = google_pubsub_subscription.pipeline.id
    silver_table     = "${var.project}:silver.hcb_account_state"
    dead_letter      = "${var.project}:ops.hcb_dead_letters"
    contract_version = "3.0.0"
  }
  on_delete = "drain"
}
