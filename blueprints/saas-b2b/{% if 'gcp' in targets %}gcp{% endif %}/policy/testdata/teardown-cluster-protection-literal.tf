# Failing case of S15: a cluster whose protection is a literal true. The person
# who tears down could not lift it without editing the code, which is what the
# variable deletion_protection replaces.
# package: tofu_teardown
# expect: the protections): gcp/policy/testdata/teardown-cluster-protection-literal.tf: google_container_cluster.main: deletion_protection is 'true'

variable "deletion_protection" {
  type     = bool
  default  = true
  nullable = false
}

resource "google_container_cluster" "main" {
  name                = "demo"
  location            = "europe-west1"
  deletion_protection = true
}
