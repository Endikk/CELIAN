# Failing case of S15: an instance with no secret of Secret Manager for its
# token. The sync of GKE would read a secret that nothing declares.
# package: tofu_memorystore
# expect: no google_secret_manager_secret.cache_auth

resource "google_memorystore_instance" "cache" {
  instance_id        = "demo-cache"
  location           = "europe-west1"
  authorization_mode = "TOKEN_AUTH"
}
