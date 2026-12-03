# terraform/ch10-guards/main.tf (excerpt): the input template in London.
resource "google_model_armor_template" "intake_input" {
  project     = var.project
  location    = var.location            # europe-west2
  template_id = "halcyon-intake-input"
  filter_config {
    pi_and_jailbreak_filter_settings {
      filter_enforcement = "ENABLED"
      confidence_level   = "MEDIUM_AND_ABOVE"
    }
    rai_settings {
      rai_filters {
        filter_type      = "HARASSMENT"
        confidence_level = "HIGH"
      }
      # HATE_SPEECH, DANGEROUS and SEXUALLY_EXPLICIT also at HIGH
    }
  }
  template_metadata {
    log_sanitize_operations = true
  }
}
