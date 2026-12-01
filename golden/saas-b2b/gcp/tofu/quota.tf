# The one hard ceiling that R-05 allows: the vCPUs of Compute Engine that the
# project may use in the region of the layer, lowered by a quota preference of
# Cloud Quotas (T161). GKE Autopilot asks Compute Engine for the nodes of its
# pods, so a lowered quota stops a mistake or a forgotten demo from growing
# past it. A budget alert caps nothing. Resource and attributes: provider page
# at v8.12.0; quota id and decrease rules: Google, read on 2026-12-01
# (research RS-16). The value is checked by gcp/policy/tofu_quota.rego (S15).
#
# The value, 8, is a proposal of [FINOPS] that Lucas validates at the GATE 2
# with the budget (principle X). The pods declare 0.06 vCPU in all, and the
# size of the nodes that Autopilot picks is not documented: the value is not
# deduced from the code (research RS-16). A quota too low stops the cluster
# from adding a node; the first apply agreed by Lucas shows the real use,
# then the value goes down or up through a reviewed change of the policy.
#
# What the quota does not cover: Cloud SQL and Memorystore are not Compute
# Engine VMs of the project, and the quota ids of external addresses and of
# GPUs are not in the pages read, so they are not lowered here (research
# RS-16, open items).
#
# Destroy, read on 2026-12-01 in the provider at v8.12.0: the delete function
# only logs that the preference "cannot be deleted from Google Cloud", empties
# its id and returns, so the state loses it and the quota stays lowered after
# the teardown (R-15). Google says the same: deleting a QuotaPreference is not
# supported, and its API (googleapis, cloudquotas/v1 proto, read on
# 2026-12-01) has create, get, list and update, no delete. The documentation of the resource lists a deletion_policy
# argument (DELETE, PREVENT, ABANDON), but the schema of 8.12.0 has none:
# OpenTofu 1.13.9 answers "An argument named deletion_policy is not expected
# here", so it is not written. To restore the quota, set it back to its
# default value in the console, which removes the override.
resource "google_cloud_quotas_quota_preference" "cpus" {
  parent     = "projects/${var.project_id}"
  name       = "compute_googleapis_com-CPUS-per-project-region_${var.region}"
  service    = "compute.googleapis.com"
  quota_id   = "CPUS-per-project-region"
  dimensions = { region = var.region }

  # The API refuses a decrease of more than 10 percent without this one check
  # ignored. Never QUOTA_DECREASE_BELOW_USAGE: S15 refuses it, so a quota
  # cannot fall under what already runs.
  ignore_safety_checks = "QUOTA_DECREASE_PERCENTAGE_TOO_HIGH"

  quota_config {
    preferred_value = 8
  }

  depends_on = [google_project_service.apis]
}
