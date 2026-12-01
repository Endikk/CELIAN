# Failing case of S15: the variable that every protection reads defaults to
# false, so that a plain apply would lift all of them (ADR-008, condition 10).
# package: tofu_teardown
# expect: the variable): gcp/policy/testdata/teardown-variable-default-false.tf: variable deletion_protection: default is 'false'

variable "deletion_protection" {
  type     = bool
  default  = false
  nullable = false
}

resource "google_container_cluster" "main" {
  name                = "demo"
  location            = "europe-west1"
  deletion_protection = var.deletion_protection
}
