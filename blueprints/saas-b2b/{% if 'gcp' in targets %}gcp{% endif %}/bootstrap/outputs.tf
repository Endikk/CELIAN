# What the user copies after the apply (gcp/README.md): the bucket and the key
# for the init of the main root, and the three values of the plan workflow,
# which go in GitHub as repository variables. None is a secret: names and
# identifiers, no token and no key (S15 refuses an output that carries one).

output "state_bucket" {
  description = "Name of the state bucket: the value of -backend-config=bucket=... at the init of gcp/envs/prod/ and of gcp/budget/, and the GitHub variable TOFU_STATE_BUCKET."
  value       = google_storage_bucket.state.name
}

output "state_encryption_key" {
  description = "Cloud KMS key of the state: the value of state_encryption_key in gcp/envs/prod/ and in gcp/budget/."
  value       = google_kms_crypto_key.state.id
}

output "workload_identity_provider" {
  description = "Full name of the federation provider: the GitHub variable GCP_WORKLOAD_IDENTITY_PROVIDER, the input workload_identity_provider of the auth action."
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "plan_service_account" {
  description = "Email of the read-only plan account: the GitHub variable GCP_PLAN_SERVICE_ACCOUNT, the input service_account of the auth action."
  value       = google_service_account.plan.email
}
