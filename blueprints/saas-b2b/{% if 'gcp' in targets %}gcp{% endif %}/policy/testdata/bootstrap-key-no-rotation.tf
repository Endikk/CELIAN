# Failing case of S15 (T162): a state key that never rotates.
# package: tofu_bootstrap
# expect: rotation_period is not written

resource "google_kms_crypto_key" "state" {
  name     = "state"
  key_ring = "projects/p/locations/europe-west9/keyRings/r"
  purpose  = "ENCRYPT_DECRYPT"

  lifecycle {
    prevent_destroy = true
  }
}
