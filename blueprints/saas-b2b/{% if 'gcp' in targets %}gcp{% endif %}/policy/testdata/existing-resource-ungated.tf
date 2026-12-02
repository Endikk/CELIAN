# Failing case of S15: a resource that the reuse input does not gate. The
# input would read the cluster and the root would create it all the same.
# package: tofu_existing
# expect: google_container_cluster.main is not gated by var.existing_cluster

resource "google_container_cluster" "main" {
  name = "demo"
}
