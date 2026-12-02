# Failing case of S15 (T161): the root lowers no quota, so nothing caps the
# vCPUs that GKE Autopilot may ask of Compute Engine (R-05).
# package: tofu_quota
# expect: no google_cloud_quotas_quota_preference

resource "google_project_service" "apis" {
  project = var.project_id
  service = "compute.googleapis.com"
}
