# Failing case of S15 (T162): a state bucket whose public access prevention is left to the default.
# package: tofu_bootstrap
# expect: public_access_prevention must be "enforced"

resource "google_storage_bucket" "state" {
  name                        = "b"
  location                    = "europe-west9"
  uniform_bucket_level_access = true
  public_access_prevention    = "inherited"
  force_destroy               = false

  versioning {
    enabled = true
  }

  lifecycle {
    prevent_destroy = true
  }
}
