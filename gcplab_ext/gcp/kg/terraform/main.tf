# Chapter 21A: Halcyon's Spanner Graph instance and database in London.
# STATIC: `terraform validate` only. Never planned or applied. Needs a GCP project and a budget decision.
terraform {
  required_version = ">= 1.9"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
}

variable "project_id" {
  type        = string
  description = "Project that will hold the KYC graph. No default: nothing is created by accident."
}

variable "processing_units" {
  type        = number
  default     = 100
  description = "Smallest size for a sandbox. Size production from a load test, not from this file."
}

provider "google" {
  project = var.project_id
  region  = "europe-west2"
}

resource "google_spanner_instance" "kyc_graph" {
  name             = "halcyon-kyc-graph"
  config           = "regional-europe-west2"
  display_name     = "Halcyon KYC graph (London)"
  edition          = "ENTERPRISE"
  processing_units = var.processing_units
  labels = {
    owner = "fincrime-platform"
    data  = "kyc-ownership"
  }
}

resource "google_spanner_database" "kyc" {
  instance                 = google_spanner_instance.kyc_graph.name
  name                     = "kyc-ownership"
  database_dialect         = "GOOGLE_STANDARD_SQL"
  version_retention_period = "7d"
  deletion_protection      = true
  ddl                      = [for s in split(";", file("${path.module}/../schema.sql")) : trimspace(join("\n", [for l in split("\n", s) : l if !startswith(trimspace(l), "--")])) if trimspace(join("\n", [for l in split("\n", s) : l if !startswith(trimspace(l), "--")])) != ""]
}

output "database" {
  value = google_spanner_database.kyc.id
}
