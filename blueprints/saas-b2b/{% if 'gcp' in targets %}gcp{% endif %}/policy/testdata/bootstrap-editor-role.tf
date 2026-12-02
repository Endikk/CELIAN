# Failing case of S15 (T162): a write role in the list of the plan account.
# package: tofu_bootstrap
# expect: roles/editor is outside the closed list of read roles

locals {
  plan_reader_roles = [
    "roles/container.viewer",
    "roles/editor",
  ]
}

resource "google_project_iam_member" "plan_reader" {
  for_each = toset(local.plan_reader_roles)
  project  = "p"
  role     = each.value
  member   = "serviceAccount:plan@p.iam.gserviceaccount.com"
}
