# Knowledge Catalog (formerly Dataplex Universal Catalog) auto data-quality scan on the silver table.
# The API, provider resources and IAM still use the dataplex name.
resource "google_dataplex_datascan" "account_state_quality" {
  location     = var.region
  data_scan_id = "hcb-account-state-quality"
  data {
    resource = "//bigquery.googleapis.com/projects/${var.project}/datasets/silver/tables/hcb_account_state"
  }
  execution_spec {
    trigger {
      schedule { cron = "30 6 * * 1-5" }
    }
  }
  data_quality_spec {
    rules {
      column    = "account_ref"
      dimension = "COMPLETENESS"
      non_null_expectation {}
    }
    rules {
      column    = "account_ref"
      dimension = "UNIQUENESS"
      uniqueness_expectation {}
    }
    rules {
      column    = "account_ref"
      dimension = "VALIDITY"
      regex_expectation { regex = "^[0-9A-Z]{12}$" }
    }
    rules {
      column    = "status"
      dimension = "VALIDITY"
      set_expectation { values = ["active", "dormant", "deceased", "frozen"] }
    }
    rules {
      column    = "balance_pence"
      dimension = "VALIDITY"
      range_expectation {
        min_value = "-10000000"
        max_value = "10000000"
      }
    }
    rules {
      dimension = "CONSISTENCY"
      threshold = 0.95
      row_condition_expectation { sql_expression = "NOT (status = 'deceased' AND in_arrears)" }
    }
    rules {
      dimension = "ACCURACY"
      name      = "reconciles-to-hcb-control-totals"
      sql_assertion {
        sql_statement = "SELECT * FROM `${var.project}.ops.hcb_reconciliation` WHERE business_date = CURRENT_DATE('Europe/London') - 1 AND status != 'MATCH'"
      }
    }
  }
}
