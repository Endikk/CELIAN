# Failing case of S15: the secret of the cache token has no read access for the
# application: the sync of GKE could not read it (ADR-007, condition 2).
# package: tofu_memorystore
# expect: no read access to cache_auth

resource "google_memorystore_instance" "cache" {
  instance_id        = "demo-cache"
  location           = "europe-west1"
  authorization_mode = "TOKEN_AUTH"
}

resource "google_secret_manager_secret" "cache_auth" {
  project   = var.project_id
  secret_id = "${var.name}-cache-auth-password"

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }
}
