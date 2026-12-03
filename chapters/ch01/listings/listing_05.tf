# Failure injection (Chapter 1): a data scientist's notebook
# project created outside the perimeter.
resource "google_project" "notebook" {
  name            = "hal-notebook-jw"
  project_id      = "hal-notebook-jw"
  folder_id       = google_folder.halcyon_ai.name
  billing_account = var.billing_account
}
