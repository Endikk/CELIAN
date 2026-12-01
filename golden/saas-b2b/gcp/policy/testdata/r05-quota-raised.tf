# Failing case of S15 (T161): the quota is set above the ceiling of the demo
# profile, which is as good as no cap (R-05).
# package: tofu_quota
# expect: above the ceiling

resource "google_cloud_quotas_quota_preference" "cpus" {
  parent               = "projects/${var.project_id}"
  name                 = "compute_googleapis_com-CPUS-per-project-region_${var.region}"
  service              = "compute.googleapis.com"
  quota_id             = "CPUS-per-project-region"
  dimensions           = { region = var.region }
  ignore_safety_checks = "QUOTA_DECREASE_PERCENTAGE_TOO_HIGH"

  quota_config {
    preferred_value = 64
  }
}
