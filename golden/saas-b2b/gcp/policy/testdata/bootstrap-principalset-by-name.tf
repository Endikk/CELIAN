# Failing case of S15 (T162): the CI account is open to a principal set that is not the numeric id of the repository.
# package: tofu_bootstrap
# expect: is not bound to attribute.repository_id

resource "google_service_account_iam_member" "federation" {
  service_account_id = "projects/p/serviceAccounts/plan@p.iam.gserviceaccount.com"
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/1/locations/global/workloadIdentityPools/ci/attribute.repository/me/x"
}
