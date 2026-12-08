# Failing case of S15: a name prefix that leaves the environment out.
# package: tofu_conventions
# expect: local.name_prefix is '${var.name}'

locals {
  name_prefix = var.name
}
