# Chapter 3A: governed CDC-to-analytics estate for Halcyon (synthetic). STATIC: never applied.
# Checked with `terraform validate` only (no credentials, no plan, no apply). Needs a Google Cloud project.
terraform {
  required_version = ">= 1.9"
  required_providers {
    google      = { source = "hashicorp/google", version = "~> 8.12" }
    google-beta = { source = "hashicorp/google-beta", version = "~> 8.12" }
  }
}

variable "project" { type = string }
variable "region" {
  type    = string
  default = "europe-west2"
  validation {
    condition     = var.region == "europe-west2"
    error_message = "Halcyon's customer data stays in London (Chapter 8)."
  }
}
variable "kms_key" { type = string } # CMEK key in europe-west2, created by the Chapter 7 security baseline
variable "template_gcs_path" { type = string }

provider "google" {
  project = var.project
  region  = var.region
}
provider "google-beta" {
  project = var.project
  region  = var.region
}

# ---------- service accounts (one per stage; no keys are created) ----------
resource "google_service_account" "pipeline" {
  account_id   = "dataeng-hcb-pipeline"
  display_name = "HCB CDC pipeline (Dataflow worker)"
}
resource "google_service_account" "cq" {
  account_id   = "dataeng-continuous-query"
  display_name = "BigQuery continuous query to Pub/Sub"
}
