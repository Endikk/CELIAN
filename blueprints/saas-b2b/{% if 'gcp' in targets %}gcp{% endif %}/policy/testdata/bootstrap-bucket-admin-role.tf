# Failing case of S15 (T162): the plan account may write the state bucket.
# package: tofu_bootstrap
# expect: roles/storage.admin is outside the closed list of read roles

resource "google_storage_bucket_iam_member" "state_reader" {
  bucket = "b"
  role   = "roles/storage.admin"
  member = "serviceAccount:plan@p.iam.gserviceaccount.com"
}
