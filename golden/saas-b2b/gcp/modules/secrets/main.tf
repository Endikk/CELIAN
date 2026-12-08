# Secret db-auth in Secret Manager (ADR-007), one secret per key of the
# Kubernetes Secret (contracts/secrets.md): the sync of GKE maps each secret
# to one key. Values written through write-only attributes only, never in the
# state nor in a plan (ADR-008, condition 3). Attributes: research RS-16.

locals {
  labels = merge(var.labels, {
    component = "secrets"
  })

  # Keys of the Kubernetes Secret db-auth, one secret of Secret Manager each,
  # named <project>-<env>-db-auth-<key>.
  db_auth_keys = toset(["username", "password"])
}

# The sync of GKE wants "the secret version in the same region as the
# cluster" (ADR-007, question 3): one replica, in the region of the cluster.
# The test of ADR-007, condition 3, tells whether that is enough.
#
# Existing project path (T166): with var.existing_secrets the secrets are read
# by name, not created, and the empty set below leaves nothing to create. Only
# their names are read, never a version: no data source here reads a value,
# which would put it in the state (S15, tofu_existing). The module still writes
# its own version into a reused secret, and grants access to it.
resource "google_secret_manager_secret" "db_auth" {
  for_each  = var.existing_secrets ? toset([]) : local.db_auth_keys
  project   = var.project_id
  secret_id = "${var.name_prefix}-db-auth-${each.key}"
  labels    = local.labels

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }
}

data "google_secret_manager_secret" "db_auth" {
  for_each  = var.existing_secrets ? local.db_auth_keys : toset([])
  project   = var.project_id
  secret_id = "${var.name_prefix}-db-auth-${each.key}"
}

locals {
  # Name and path of each secret of db-auth, created or read.
  db_auth_secret_names = merge(
    { for key, secret in google_secret_manager_secret.db_auth : key => secret.secret_id },
    { for key, secret in data.google_secret_manager_secret.db_auth : key => secret.secret_id },
  )
  db_auth_secret_paths = merge(
    { for key, secret in google_secret_manager_secret.db_auth : key => secret.name },
    { for key, secret in data.google_secret_manager_secret.db_auth : key => secret.name },
  )
}

resource "google_secret_manager_secret_version" "db_auth_username" {
  secret                 = local.db_auth_secret_paths["username"]
  secret_data_wo         = var.db_username
  secret_data_wo_version = 1
}

resource "google_secret_manager_secret_version" "db_auth_password" {
  secret         = local.db_auth_secret_paths["password"]
  secret_data_wo = var.db_password
  # Raise it together with password_wo_version of google_sql_user.app
  # (module database).
  secret_data_wo_version = 1
}

data "google_project" "main" {
  project_id = var.project_id
}

# ADR-007, condition 2: read access secret by secret, for the Kubernetes
# service account of the application only, through its Workload Identity
# principal; never a binding at the project level.
resource "google_secret_manager_secret_iam_member" "db_auth" {
  for_each  = local.db_auth_secret_names
  project   = var.project_id
  secret_id = each.value
  role      = "roles/secretmanager.secretAccessor"
  member    = "principal://iam.googleapis.com/projects/${data.google_project.main.number}/locations/global/workloadIdentityPools/${var.project_id}.svc.id.goog/subject/ns/${var.app_namespace}/sa/${var.app_service_account}"
}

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
# name, not created.
resource "google_secret_manager_secret" "cache_auth" {
  count     = var.existing_secrets ? 0 : 1
  project   = var.project_id
  secret_id = "${var.name_prefix}-cache-auth-password"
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
}

data "google_secret_manager_secret" "cache_auth" {
  count     = var.existing_secrets ? 1 : 0
  project   = var.project_id
  secret_id = "${var.name_prefix}-cache-auth-password"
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
