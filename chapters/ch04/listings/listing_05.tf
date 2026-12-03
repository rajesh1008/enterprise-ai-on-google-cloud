resource "google_iam_workload_identity_pool_provider" "onprem_x509" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.onprem_prod.workload_identity_pool_id
  workload_identity_pool_provider_id = "onprem-x509"
  attribute_mapping = {
    "google.subject" = "assertion.subject.dn.cn"
    "attribute.ou"   = "assertion.subject.dn.ou"
  }
  attribute_condition = "'halcyon-core-adapter' in assertion.subject.dn.ou || 'halcyon-scanner' in assertion.subject.dn.ou"
  x509 {
    trust_store {
      trust_anchors {
        pem_certificate = var.onprem_ca_pem
      }
    }
  }
}
