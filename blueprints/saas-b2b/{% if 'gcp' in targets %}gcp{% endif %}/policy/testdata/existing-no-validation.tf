# Failing case of S15: a reuse input with no validation, so any string reaches
# the data source.
# package: tofu_existing
# expect: existing_cluster has no validation

variable "existing_cluster" {
  type    = string
  default = null
}
