# Failing case of S15: the secret of the cache token is named after the
# database. The SecretProviderClass of gcp/k8s/values/ reads
# <name>-cache-auth-password, and S31 checks that name.
# package: tofu_memorystore
# expect: cache_auth: secret_id is

resource "google_memorystore_instance" "cache" {
  instance_id        = "demo-cache"
  location           = "europe-west1"
  authorization_mode = "TOKEN_AUTH"
}

resource "google_secret_manager_secret" "cache_auth" {
  project   = var.project_id
  secret_id = "${var.name}-db-auth-password"

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }
}
