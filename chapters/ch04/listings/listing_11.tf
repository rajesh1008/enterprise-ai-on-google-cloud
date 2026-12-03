resource "google_org_policy_policy" "require_cmek" {
  name   = "folders/${var.folder_id}/policies/gcp.restrictNonCmekServices"
  parent = "folders/${var.folder_id}"
  spec {
    rules {
      values {
        denied_values = ["aiplatform.googleapis.com", "bigquery.googleapis.com", "storage.googleapis.com",
                         "logging.googleapis.com", "secretmanager.googleapis.com"]
      }
    }
  }
}
