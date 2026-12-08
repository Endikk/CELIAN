# The bucket of the state and the Cloud KMS key that encrypts it (T162;
# ADR-008, conditions 2 and question 1). Both are created here, once, because
# the other roots read them at `tofu init`: the state needs its bucket before
# the first init, and the native encryption of OpenTofu needs its key.
#
# The state holds what the providers return, secrets included when a
# resource has no write-only attribute, so the bucket is private, versioned,
# and never removed by accident (prevent_destroy). Each fact below names its
# source, read on 2026-12-01.

locals {
  # Naming rule of gcp/README.md: <project>-<env>-<component>.
  name_prefix = "${var.name}-${var.env}"

  # Labels of every resource that takes them, and default_labels of the
  # provider (versions.tf).
  labels = merge({
    app        = var.name
    env        = var.env
    managed-by = "opentofu"
    component  = "bootstrap"
  })

  # A bucket name is unique in the world: the project id, unique too and
  # known before anything is created, closes it. 63 characters at most:
  # 25 for the prefix, 7 for -state-, 30 for the project id.
  state_bucket = "${local.name_prefix}-state-${var.project_id}"
}

# Trivy AVD-GCP-0066 (LOW), bucket not encrypted with a customer-managed key:
# justified, for a security review. OpenTofu encrypts the state and the plans
# itself, AES-GCM with a data key that this very Cloud KMS key protects, before
# anything reaches the bucket (ADR-008, condition 2, enforced = true). A
# server-side key on the bucket would encrypt ciphertext a second time, and it
# needs the Cloud Storage service agent to hold the key, a grant whose exact
# form no page read confirms. Revisit if the bucket ever holds anything that
# OpenTofu does not encrypt.
#trivy:ignore:AVD-GCP-0066
resource "google_storage_bucket" "state" {
  project  = var.project_id
  name     = local.state_bucket
  location = var.region
  labels   = local.labels

  # IAM alone decides who reads the state, and no object or bucket can be made
  # public (provider page of google_storage_bucket, v8.12.0).
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  # Object Versioning, as the page of the gcs backend of OpenTofu recommends
  # ("highly recommended"): a bad apply is undone by restoring an earlier
  # generation of the state, whenever it is noticed. Google recommends soft
  # delete over versioning against deletions (page "Object Versioning", read
  # on 2026-12-01), and says both may be on together. Chosen here: versioning
  # alone, soft delete off. Soft delete keeps an overwritten or deleted object
  # for 7 to 90 days only, and bills it as storage; the history of a state is
  # needed beyond 90 days sometimes, and versioning gives it with the rule
  # below as its bound. Two mechanisms on a few kilobytes of state would pay
  # twice for the same protection.
  versioning {
    enabled = true
  }

  # Without a bound, "there is no default limit on the number of object
  # versions", and each noncurrent version is billed like a live object (same
  # page). This rule deletes an archived version once 30 newer ones exist.
  lifecycle_rule {
    action {
      type = "Delete"
    }

    condition {
      num_newer_versions = 30
      with_state         = "ARCHIVED"
    }
  }

  # 0 disables soft delete (provider page: "To disable the soft delete policy
  # on a bucket, this field must be set to 0"). Written out, so that the
  # default of the service (7 days) is not the choice by omission.
  soft_delete_policy {
    retention_duration_seconds = 0
  }

  lifecycle {
    prevent_destroy = true
  }

  depends_on = [google_project_service.apis]
}

resource "google_kms_key_ring" "state" {
  project  = var.project_id
  name     = "${local.name_prefix}-state"
  location = var.region

  # Key rings cannot be deleted from Google Cloud, and a destroy would only
  # drop this one from the state (provider page of google_kms_crypto_key,
  # v8.12.0).
  lifecycle {
    prevent_destroy = true
  }

  depends_on = [google_project_service.apis]
}

resource "google_kms_crypto_key" "state" {
  name     = "state"
  key_ring = google_kms_key_ring.state.id
  purpose  = "ENCRYPT_DECRYPT"
  labels   = local.labels

  # Every 90 days, the period of the example of the provider page. OpenTofu
  # encrypts a data key with this key at each run and stores the result with
  # the state (key provider gcp_kms, internal/encryption/keyprovider/gcp_kms
  # of opentofu/opentofu, read on 2026-12-01). A rotation "doesn't disable or
  # delete previous key versions" and does not re-encrypt existing data
  # (Google, "Key rotation", read on 2026-12-01). That page does not say that
  # a ciphertext names the version that made it, so that a state written
  # before a rotation still decrypts after it is not proven (gcp/README.md).
  rotation_period = "7776000s"

  # Without this key, state and plans cannot be read back (OpenTofu, "State
  # and plan encryption": "unrecoverable without the appropriate encryption
  # key"), and destroying the resource deletes every key version.
  lifecycle {
    prevent_destroy = true
  }
}
