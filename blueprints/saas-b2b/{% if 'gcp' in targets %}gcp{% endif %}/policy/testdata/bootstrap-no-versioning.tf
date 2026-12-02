# Failing case of S15 (T162): a state bucket that keeps no earlier version of the state.
# package: tofu_bootstrap
# expect: versioning.enabled must be true

resource "google_storage_bucket" "state" {
  name                        = "b"
  location                    = "europe-west9"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = false
  }

  lifecycle {
    prevent_destroy = true
  }
}
