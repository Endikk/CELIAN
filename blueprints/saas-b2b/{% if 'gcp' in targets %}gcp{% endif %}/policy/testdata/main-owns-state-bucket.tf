# Failing case of S15 (T162): the main root declares the state bucket that the bootstrap creates.
# package: tofu_main_no_bootstrap
# expect: google_storage_bucket.state belongs to gcp/bootstrap/

resource "google_storage_bucket" "state" {
  name     = "b"
  location = "europe-west9"
}
