# Failing case of S15 (T162): the main root declares the federation pool that the bootstrap creates.
# package: tofu_main_no_bootstrap
# expect: google_iam_workload_identity_pool.ci belongs to gcp/bootstrap/

resource "google_iam_workload_identity_pool" "ci" {
  workload_identity_pool_id = "ci"
}
