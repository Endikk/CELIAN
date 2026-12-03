# Failing case of S15 (T162): the key is created before the API that serves it is enabled.
# package: tofu_bootstrap
# expect: API cloudkms.googleapis.com is not enabled

locals {
  services = [
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "storage.googleapis.com",
    "sts.googleapis.com",
  ]
}

resource "google_project_service" "apis" {
  for_each           = toset(local.services)
  project            = "p"
  service            = each.value
  disable_on_destroy = false
}
