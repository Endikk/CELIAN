# Failing case of S15 (T161): the quota may drop below what is in use, which
# would stop Autopilot from adding a node to a running cluster (R-05).
# package: tofu_quota
# expect: QUOTA_DECREASE_BELOW_USAGE

resource "google_cloud_quotas_quota_preference" "cpus" {
  parent               = "projects/${var.project_id}"
  name                 = "compute_googleapis_com-CPUS-per-project-region_${var.region}"
  service              = "compute.googleapis.com"
  quota_id             = "CPUS-per-project-region"
  dimensions           = { region = var.region }
  ignore_safety_checks = "QUOTA_DECREASE_BELOW_USAGE"

  quota_config {
    preferred_value = 8
  }
}
