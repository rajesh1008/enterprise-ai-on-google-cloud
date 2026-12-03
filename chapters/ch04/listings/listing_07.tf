ingress_policies {
  title = "core banking adapter publishes referrals"
  ingress_from {
    identities = [var.core_adapter_principal]          # federated X.509 subject
    sources {
      access_level = google_access_context_manager_access_level.onprem_interconnect.name
    }
  }
  ingress_to {
    resources = ["projects/${var.project_numbers["halcyon-agents-prod"]}"]
    operations {
      service_name = "pubsub.googleapis.com"
      method_selectors { method = "Publisher.Publish" }
    }
  }
}
