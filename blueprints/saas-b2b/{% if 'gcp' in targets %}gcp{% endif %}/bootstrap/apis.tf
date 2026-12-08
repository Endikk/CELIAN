# APIs that this root needs, enabled on the existing project. Kept at destroy:
# other resources of the project may use them (disable_on_destroy = false).
# The main root enables its own list again in gcp/envs/prod/apis.tf: a root enables
# what it uses, and an API already enabled is not an error (an apply that finds
# it on changes nothing).
#
# - cloudkms: the key that encrypts the state and the plans. It is created
#   here, and the other roots read it before they run, so the API belongs to
#   this root and not to the main one (ADR-008, condition 2).
# - storage: the bucket of the state. The name is that of the host of the API;
#   no page read confirms it as the name of the service (gcp/README.md).
# - iam, iamcredentials, sts: the federation, which exchanges the GitHub token
#   for a short-lived one and lets the plan account be impersonated.
# - cloudresourcemanager: the grants of roles on the project.
# Service Usage is on by default in a project, and this root does not manage
# it (Google, "Enable and disable services", read on 2026-12-01).

locals {
  services = [
    "cloudkms.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "storage.googleapis.com",
    "sts.googleapis.com",
  ]
}

resource "google_project_service" "apis" {
  for_each           = toset(local.services)
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}
