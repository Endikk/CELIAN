# Identity of the CI by Workload Identity Federation, without any service
# account key (ADR-008, condition 1; R-19), moved here from gcp/envs/prod/ (T162).
# Two reasons for the move. The pool and the account must exist before the
# first plan of the main root, which this CI runs, so the main root cannot
# create them. And their grants on the state bucket and the key can only be
# written in the root that creates the bucket and the key.
#
# What the CI may do: run `tofu plan` on a pull request, read-only. Nothing
# here lets it apply, and no account of this layer can (principle X): an apply
# stays a choice of the user, from their own terminal (gcp/README.md).
#
# GitHub writes the numeric ids of the repository and of its owner in its
# tokens; Google recommends them over the names, which a third party can take
# over after a rename ("Workload Identity Federation with deployment
# pipelines", read on 2026-12-01).

resource "google_iam_workload_identity_pool" "ci" {
  project                   = var.project_id
  workload_identity_pool_id = "${local.name_prefix}-ci"

  depends_on = [google_project_service.apis]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.ci.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"

  attribute_mapping = {
    "google.subject"                = "assertion.sub"
    "attribute.repository_id"       = "assertion.repository_id"
    "attribute.repository_owner_id" = "assertion.repository_owner_id"
    "attribute.environment"         = "assertion.environment"
    "attribute.event_name"          = "assertion.event_name"
  }

  # Only the plan job of a pull request of this repository gets a token:
  # - the numeric ids of the repository and of its owner;
  # - the environment, which the job names and which holds the required
  #   reviewers: a plan reads the state, which holds secrets, so someone
  #   approves each run after reading the diff. A token requested by a job
  #   without that environment has no such claim and is refused;
  # - the event, pull_request. A push, a schedule, a manual run or a
  #   workflow_run does not get it.
  # The ref is no help here: on a pull request it is refs/pull/<n>/merge. The
  # claim definitions are those of the GitHub page "OpenID Connect reference"
  # (read on 2026-12-01). Each interpolated variable has a validation block
  # (variables.tf), so that a quote cannot rewrite this CEL expression, and S15
  # refuses an OR in it.
  attribute_condition = "assertion.repository_id == '${var.github_repository_id}' && assertion.repository_owner_id == '${var.github_repository_owner_id}' && assertion.environment == '${var.github_environment}' && assertion.event_name == 'pull_request'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com/"
  }
}

# Google recommends direct access of the federated principal first, and an
# account to impersonate only where an API does not accept it ("Workload
# Identity Federation with deployment pipelines", read on 2026-12-01). The
# account is kept here, as the golden did: no page read says which of the APIs
# of the plan accept a federated principal, and one account holds the roles of
# the plan in one place. To try the direct access, grant the same roles to the
# principal set and drop the service_account input of the workflow (not proven).
resource "google_service_account" "plan" {
  project      = var.project_id
  account_id   = "${local.name_prefix}-plan"
  display_name = "Plan of the CI of ${local.name_prefix}, read-only, federated, without key"

  depends_on = [google_project_service.apis]
}

# Only the repository, by its numeric id, may impersonate the plan account.
resource "google_service_account_iam_member" "federation" {
  service_account_id = google_service_account.plan.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.ci.name}/attribute.repository_id/${var.github_repository_id}"
}

# ADR-008, question 3: read roles by service, replacing roles/viewer, a basic
# role that Google advises against in production. Each name and its read-only
# description were read on 2026-12-01 in docs.cloud.google.com/iam/docs/roles-permissions/<service>.
# S15 keeps this list closed (allowed_roles of gcp/policy/tofu_bootstrap.rego).
# secretmanager.viewer reads the metadata of a secret, never its value (it
# holds no secretmanager.versions.access).
#
# Not covered, because no role name was read: the networks, subnetworks and
# addresses of Compute Engine, the service connection policy of Network
# Connectivity (the page has no viewer role for it), the service accounts and
# the IAM policy of the project. The first plan on a project tells which 403
# remain; plan_reader_extra_roles adds a viewer role without editing this file
# (gcp/README.md). container.viewer gives access to the objects of the
# clusters: the security reviewer checks that it reads no Kubernetes Secret.
locals {
  plan_reader_roles = toset(concat([
    "roles/artifactregistry.reader",
    "roles/cloudsql.viewer",
    "roles/container.viewer",
    "roles/gkehub.viewer",
    "roles/memorystore.viewer",
    "roles/secretmanager.viewer",
    "roles/servicenetworking.viewer",
    "roles/serviceusage.serviceUsageViewer",
  ], var.plan_reader_extra_roles))
}

resource "google_project_iam_member" "plan_reader" {
  for_each = local.plan_reader_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.plan.email}"
}

# The state: read and list objects. The plan runs with -lock=false, so it
# never writes the lock file. Not proven: the page of the gcs backend asks
# for Storage Object Admin, and whether the read role is enough for init and
# plan is for the first plan to tell.
resource "google_storage_bucket_iam_member" "state_reader" {
  bucket = google_storage_bucket.state.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.plan.email}"
}

# The key provider of OpenTofu calls Encrypt with the key, and Decrypt when
# the state already holds a data key (code read on 2026-12-01), so the plan
# needs both, on this key only.
resource "google_kms_crypto_key_iam_member" "state_key" {
  crypto_key_id = google_kms_crypto_key.state.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${google_service_account.plan.email}"
}
