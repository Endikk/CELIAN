# Failing case of S15 (T162): a push gets the read-only plan token, which is not the event of the plan workflow.
# package: tofu_bootstrap
# expect: assertion.event_name must be 'pull_request'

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
  attribute_condition                = "assertion.repository_id == '${var.repo_id}' && assertion.repository_owner_id == '2' && assertion.environment == 'gcp-plan' && assertion.event_name == 'push'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com/"
  }
}
