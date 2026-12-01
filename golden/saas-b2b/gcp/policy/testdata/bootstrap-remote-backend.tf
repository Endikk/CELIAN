# Failing case of S15 (T162): the bootstrap keeps its state in the bucket that it has to create.
# package: tofu_bootstrap
# expect: declares a backend

terraform {
  backend "gcs" {
    prefix = "bootstrap"
  }
}
