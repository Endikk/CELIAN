# Failing case of S15: a reuse input whose default reuses something. The
# default path must create everything, so the default is null.
# package: tofu_existing
# expect: existing_network has a default

variable "existing_network" {
  type    = string
  default = "shared-vpc"

  validation {
    condition     = var.existing_network == null || can(regex("^[a-z]$", var.existing_network))
    error_message = "existing_network: a network name."
  }
}
