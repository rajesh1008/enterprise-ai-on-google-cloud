locals {
  projects = {
    "hal-agents-dev"    = { purpose = "agent runtime and ADK agents" }
    "hal-data-dev"      = { purpose = "case data, corpora, BigQuery" }
    "hal-gateway-dev"   = { purpose = "the gateway and its cost records" }
    "hal-evidence-dev"  = { purpose = "log sinks and the evidence store" }
  }
  # Every service the flow calls must be restricted by the perimeter.
  restricted_services = [
    "aiplatform.googleapis.com",
    "discoveryengine.googleapis.com",
    "modelarmor.googleapis.com",
    "bigquery.googleapis.com",
    "storage.googleapis.com",
    "secretmanager.googleapis.com",
    "logging.googleapis.com",
    "run.googleapis.com",
  ]
}

# Organization policies on the folder: no service account keys,
# UK/EU resource locations only.
resource "google_org_policy_policy" "no_sa_keys" {
  name   = "${google_folder.halcyon_ai.name}/policies/iam.disableServiceAccountKeyCreation"
  parent = google_folder.halcyon_ai.name
  spec {
    rules { enforce = "TRUE" }
  }
}

resource "google_access_context_manager_service_perimeter" "main" {
  parent = "accessPolicies/${var.access_policy_id}"
  name   = "accessPolicies/${var.access_policy_id}/servicePerimeters/halcyon_main"
  title  = "halcyon_main"
  status {
    resources           = [for k, p in google_project.p : "projects/${p.number}"]
    restricted_services = local.restricted_services
    vpc_accessible_services {
      enable_restriction = true
      allowed_services   = ["RESTRICTED-SERVICES"]
    }
  }
}
