# Failing case of S15 (T162): a state bucket that a destroy empties and removes.
# package: tofu_bootstrap
# expect: force_destroy must not be true

resource "google_storage_bucket" "state" {
  name                        = "b"
  location                    = "europe-west9"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  versioning {
    enabled = true
  }

  lifecycle {
    prevent_destroy = true
  }
}
