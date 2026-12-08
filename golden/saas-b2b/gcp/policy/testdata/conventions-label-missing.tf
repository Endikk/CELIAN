# Failing case of S15: a resource that takes labels and carries none.
# package: tofu_conventions
# expect: google_memorystore_instance.cache: labels is not local.labels

resource "google_memorystore_instance" "cache" {
  instance_id = "${var.name_prefix}-cache"
}
