# Failing case of S15 (T162): a filter on the repository name, which a third party can take over after a rename.
# package: tofu_bootstrap
# expect: filters on a name (repository or repository_owner); use the numeric *_id claims

variable "repo_id" {
  type = string

  validation {
    condition     = can(regex("^[0-9]+$", var.repo_id))
    error_message = "digits only"
  }
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = "ci"
  workload_identity_pool_provider_id = "github"
  attribute_condition                = "assertion.repository == 'me/x' && assertion.repository_id == '${var.repo_id}' && assertion.repository_owner_id == '2' && assertion.environment == 'gcp-plan' && assertion.event_name == 'pull_request'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com/"
  }
}
