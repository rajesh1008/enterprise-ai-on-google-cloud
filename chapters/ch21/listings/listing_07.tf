# terraform/ch11-evidence/main.tf (excerpt). BigQuery is absent from the list: its Data Access logs cannot be disabled.
locals {
  data_path_services = ["aiplatform.googleapis.com", "storage.googleapis.com", "secretmanager.googleapis.com"]
}

resource "google_project_iam_audit_config" "data_access" {
  for_each = toset(local.data_path_services)
  project  = var.project
  service  = each.value
  audit_log_config { log_type = "ADMIN_READ" }
  audit_log_config { log_type = "DATA_READ" }
  audit_log_config { log_type = "DATA_WRITE" }
}

resource "google_logging_project_bucket_config" "ai_evidence" {
  project        = var.evidence_project
  location       = var.location          # europe-west2
  bucket_id      = "ai-evidence"
  retention_days = var.retention_days    # 2555: seven years (synthetic policy)
  locked         = false                 # irreversible when true: a separate, ticketed change
}

resource "google_logging_project_sink" "ai_evidence" {
  project                = var.project
  name                   = "ai-evidence"
  destination            = "logging.googleapis.com/projects/${var.evidence_project}/locations/${var.location}/buckets/ai-evidence"
  filter                 = "logName:\"cloudaudit.googleapis.com\" OR logName:\"logs/halcyon-agent-trace\" OR logName:\"aiplatform.googleapis.com%2Finference_request\""
  unique_writer_identity = true
}
