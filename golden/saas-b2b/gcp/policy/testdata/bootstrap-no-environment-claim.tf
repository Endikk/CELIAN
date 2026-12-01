# Failing case of S15 (T162): a federation that any job of the repository can use, whatever its environment.
# package: tofu_bootstrap
# expect: attribute_condition does not check assertion.environment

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
  attribute_condition                = "assertion.repository_id == '${var.repo_id}' && assertion.repository_owner_id == '2' && assertion.event_name == 'pull_request'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com/"
  }
}
