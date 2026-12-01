# Failing case of S15 (T162): a state bucket that a plain destroy may remove.
# package: tofu_bootstrap
# expect: lifecycle.prevent_destroy must be true

resource "google_storage_bucket" "state" {
  name                        = "b"
  location                    = "europe-west9"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = true
  }
}
