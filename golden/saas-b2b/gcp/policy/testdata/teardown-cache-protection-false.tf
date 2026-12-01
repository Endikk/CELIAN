# Failing case of S15: an instance whose deletion protection is written false,
# which the two-step teardown of ADR-008 (condition 10) must keep behind the
# variable deletion_protection.
# package: tofu_teardown
# expect: the protections): gcp/policy/testdata/teardown-cache-protection-false.tf: google_memorystore_instance.cache: deletion_protection_enabled is 'false'

variable "deletion_protection" {
  type     = bool
  default  = true
  nullable = false
}

resource "google_memorystore_instance" "cache" {
  instance_id                 = "demo-cache"
  location                    = "europe-west1"
  deletion_protection_enabled = false
}
