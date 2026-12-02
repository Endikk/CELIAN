# OpenTofu settings of the gcp layer (ADR-008): providers pinned by version
# and by .terraform.lock.hcl, a partial GCS backend, and the native encryption
# of the state and of the plans. Versions and syntax: research RS-16.
#
# Principle X: nothing in this repository plans, applies or destroys this
# root. The checks run `tofu init -backend=false -lockfile=readonly` and
# `tofu validate`, without any credential (gcp/tests/static/s14-tofu-validate.sh).

terraform {
  # Ephemeral resources and write-only attributes need OpenTofu 1.11 or later
  # (ADR-008, condition 3). The checks use the version of
  # tests/tools/install.sh.
  required_version = ">= 1.11.0"

  # The source names the registry of OpenTofu: Renovate looks the versions up
  # there without reading the lock, and S15 refuses any other host (RS-16).
  required_providers {
    google = {
      source  = "registry.opentofu.org/hashicorp/google"
      version = "8.12.0"
    }
    random = {
      source  = "registry.opentofu.org/hashicorp/random"
      version = "3.9.1"
    }
  }

  # Partial configuration: the bucket comes at `tofu init`, by
  # -backend-config, from whoever runs the first apply with the agreement of
  # the project team. The bucket, the Cloud KMS key and the identity of the CI are created
  # by the bootstrap root, gcp/bootstrap/ (T162), which runs first and prints
  # both values (ADR-008, scope; R-19). The prefix is written here, so that S15 can show that it
  # differs from the one of the budget root, gcp/budget/ (T110): the two
  # states are two objects of the bucket. Never pass `prefix` to
  # -backend-config: a command-line value overrides this one.
  backend "gcs" {
    prefix = "main"
  }

  # ADR-008, condition 2: the state and the plans are encrypted by OpenTofu
  # with a Cloud KMS key, and refused unencrypted. Without that key, state and
  # plans cannot be read back: it is guarded like the state itself (R-19).
  encryption {
    key_provider "gcp_kms" "state" {
      kms_encryption_key = var.state_encryption_key
      # AES-GCM takes keys of 16, 24 or 32 bytes.
      key_length = 32
    }

    method "aes_gcm" "state" {
      keys = key_provider.gcp_kms.state
    }

    state {
      method   = method.aes_gcm.state
      enforced = true
    }

    plan {
      method   = method.aes_gcm.state
      enforced = true
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
