# Failing case of S15: the labels of a module without the label component.
# package: tofu_conventions
# expect: local.labels reads var.labels and adds no component

locals {
  labels = merge(var.labels, {
    app = "other"
  })
}
