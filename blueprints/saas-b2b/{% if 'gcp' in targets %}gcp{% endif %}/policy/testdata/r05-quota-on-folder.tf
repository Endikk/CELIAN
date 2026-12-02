# Failing case of S15 (T161): the quota is set on a folder, so it would lower
# the quota of every project under it, not only the demo project (R-05).
# package: tofu_quota
# expect: parent

resource "google_cloud_quotas_quota_preference" "cpus" {
  parent               = "folders/123456789"
  name                 = "compute_googleapis_com-CPUS-per-project-region_${var.region}"
  service              = "compute.googleapis.com"
  quota_id             = "CPUS-per-project-region"
  dimensions           = { region = var.region }
  ignore_safety_checks = "QUOTA_DECREASE_PERCENTAGE_TOO_HIGH"

  quota_config {
    preferred_value = 8
  }
}
