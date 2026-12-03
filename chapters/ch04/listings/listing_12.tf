resource "google_secret_manager_regional_secret_iam_member" "accessor" {
  for_each  = local.secrets
  project   = var.project
  location  = var.home
  secret_id = google_secret_manager_regional_secret.tool[each.key].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${each.value.accessor}"
  condition {
    title      = "until-access-review"
    expression = "request.time < timestamp(\"2027-01-31T00:00:00Z\")"
  }
}
