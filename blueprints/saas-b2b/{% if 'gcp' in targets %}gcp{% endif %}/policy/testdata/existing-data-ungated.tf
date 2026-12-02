# Failing case of S15: a data source of the reuse path read at every plan,
# even by a user who reuses nothing, and who then fails on an object that
# does not exist.
# package: tofu_existing
# expect: data.google_compute_network.existing is not gated by var.existing_network

data "google_compute_network" "existing" {
  name = "shared-vpc"
}
