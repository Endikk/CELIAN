# Failing case of S15 (T162): a key for the plan account, where the federation has no key.
# package: tofu_bootstrap
# expect: no service account key

resource "google_service_account_key" "plan" {
  service_account_id = "projects/p/serviceAccounts/plan@p.iam.gserviceaccount.com"
}
