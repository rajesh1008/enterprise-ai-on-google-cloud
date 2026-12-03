# Ingestion: an Avro-schema'd topic, a dead-letter topic and a BigQuery subscription for the raw (bronze) copy.
resource "google_pubsub_schema" "custrec_event" {
  name       = "hcb-custrec-event"
  type       = "AVRO"
  definition = file("${path.module}/../custrec_event.avsc")
}

resource "google_pubsub_topic" "custrec" {
  name         = "hcb-custrec-cdc"
  kms_key_name = var.kms_key
  message_storage_policy {
    allowed_persistence_regions = [var.region]
    enforce_in_transit          = true
  }
  schema_settings {
    schema   = google_pubsub_schema.custrec_event.id
    encoding = "JSON"
  }
}

resource "google_pubsub_topic" "custrec_dlq" {
  name         = "hcb-custrec-cdc-dead-letter"
  kms_key_name = var.kms_key
  message_storage_policy {
    allowed_persistence_regions = [var.region]
  }
}

# Raw copy of every message as delivered (at-least-once): duplicates are expected and kept, with metadata.
resource "google_pubsub_subscription" "bronze" {
  name  = "hcb-custrec-to-bronze"
  topic = google_pubsub_topic.custrec.id
  bigquery_config {
    table            = "${var.project}.${google_bigquery_dataset.bronze.dataset_id}.hcb_custrec_events"
    use_topic_schema = true
    write_metadata   = true
  }
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.custrec_dlq.id
    max_delivery_attempts = 5
  }
}

# The Dataflow pipeline reads its own subscription (pull); Dataflow provides exactly-once processing in its
# default streaming mode.
resource "google_pubsub_subscription" "pipeline" {
  name                       = "hcb-custrec-to-dataflow"
  topic                      = google_pubsub_topic.custrec.id
  ack_deadline_seconds       = 60
  message_retention_duration = "604800s"
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.custrec_dlq.id
    max_delivery_attempts = 5
  }
}

# Event-driven consumers (agents) get changes from a continuous query, on a topic without a schema
# (continuous queries cannot export to a topic that has one).
resource "google_pubsub_topic" "arrears_changes" {
  name         = "hcb-arrears-changes"
  kms_key_name = var.kms_key
  message_storage_policy {
    allowed_persistence_regions = [var.region]
  }
}
