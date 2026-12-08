# State of the environment: a partial GCS backend, and the native encryption
# of the state and of the plans (ADR-008, condition 2). Syntax: research RS-16.
terraform {
  # Partial configuration: the bucket comes at `tofu init`, by
  # -backend-config, from whoever runs the first apply with the agreement of
  # the project team. The bucket, the Cloud KMS key and the identity of the CI
  # are created by the bootstrap root, gcp/bootstrap/ (T162), which runs first
  # and prints both values (ADR-008, scope; R-19). The prefix is written here,
  # so that S15 can show that it differs from the one of the budget root,
  # gcp/budget/ (T110): the two states are two objects of the bucket. Never
  # pass `prefix` to -backend-config: a command-line value overrides this one.
  # The prefix stays "main", the one of the former gcp/tofu/ root, so that
  # the state already written is the one this root reads; an environment
  # added beside it takes a prefix of its own (gcp/README.md).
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
