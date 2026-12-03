# Long-history archive of the silver table as an Iceberg managed table in BigQuery (formerly BigLake Iceberg
# tables). Data stays in a London bucket Halcyon owns. Note the documented limits: no managed disaster
# recovery, no fail-safe period, no authorized views, no CHANGES function, one concurrent mutating DML job.
resource "google_storage_bucket" "lakehouse" {
  name                        = "${var.project}-hcb-lakehouse"
  location                    = "EUROPE-WEST2"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  versioning { enabled = true }
  encryption { default_kms_key_name = var.kms_key }
}

resource "google_bigquery_connection" "lakehouse" {
  connection_id = "hcb-lakehouse"
  location      = var.region
  cloud_resource {}
}

resource "google_storage_bucket_iam_member" "lakehouse_conn" {
  bucket = google_storage_bucket.lakehouse.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_bigquery_connection.lakehouse.cloud_resource[0].service_account_id}"
}
