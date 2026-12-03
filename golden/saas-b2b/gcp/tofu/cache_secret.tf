# Secret cache-auth in Secret Manager (ADR-015, conditions 7 and 18; ADR-007),
# the one key of the Kubernetes Secret: password. The sync of GKE maps this
# secret to the key (contracts/secrets.md), as it does for db-auth.
#
# The secret is declared and holds no version. The token of the `default`
# user comes from google_memorystore_auth_token, which no published version of
# the google provider has (8.12.0, the pinned one; releases read on
# 2026-11-30, tasks.md, gap 225). The day it is published and the security reviewer has read
# its page, a google_secret_manager_secret_version with secret_data_wo and
# secret_data_wo_version fills this secret; the version number that
# gcp/k8s/values/secret-provider-class.yaml reads is then 1 (tasks.md, gap 198).
# Until then Secret Manager has no version to give. The page of Google on the
# sync says nothing about a missing version (read on 2026-11-30): if the sync
# creates no Secret, the Secret volume of the API, which is not optional, keeps
# the pod from starting, and nothing starts with an empty password. To read at
# the first apply (tasks.md, gap 225). No token is copied by hand, and no
# gcloud call or script fills the secret (ADR-015, condition 18).

#
# Existing project path (T166): with var.existing_secrets the secret is read by
# name, not created. count and the moved block keep the address of a state
# written before the count existed.
resource "google_secret_manager_secret" "cache_auth" {
  count     = var.existing_secrets ? 0 : 1
  project   = var.project_id
  secret_id = "${var.name}-cache-auth-password"
  labels    = local.labels

  # One replica, in the region of the cluster, as the secrets of db-auth: the
  # sync of GKE wants the secret version in the region of the cluster
  # (ADR-007, question 3).
  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }

  depends_on = [google_project_service.apis]
}

moved {
  from = google_secret_manager_secret.cache_auth
  to   = google_secret_manager_secret.cache_auth[0]
}

data "google_secret_manager_secret" "cache_auth" {
  count     = var.existing_secrets ? 1 : 0
  project   = var.project_id
  secret_id = "${var.name}-cache-auth-password"
}

# ADR-007, condition 2: read access to this secret only, for the Workload
# Identity principal of the application, through the same account as db-auth.
resource "google_secret_manager_secret_iam_member" "cache_auth" {
  project = var.project_id
  # The secret of the stack, created or read.
  secret_id = one(concat(
    [for secret in google_secret_manager_secret.cache_auth : secret.secret_id],
    [for secret in data.google_secret_manager_secret.cache_auth : secret.secret_id],
  ))
  role   = "roles/secretmanager.secretAccessor"
  member = "principal://iam.googleapis.com/projects/${data.google_project.main.number}/locations/global/workloadIdentityPools/${var.project_id}.svc.id.goog/subject/ns/${var.app_namespace}/sa/${var.app_service_account}"
}
