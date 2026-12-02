# Failing case of S15: the host, the port and the CA of the cache are not
# output. The user copies them into gcp/k8s/values/ after the apply, and
# Config Sync reads a manifest from Git.
# package: tofu_memorystore
# expect: no output cache_server_ca_certs

resource "google_memorystore_instance" "cache" {
  instance_id        = "demo-cache"
  location           = "europe-west1"
  authorization_mode = "TOKEN_AUTH"
}
