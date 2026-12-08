# OpenTofu settings of the bootstrap root (T162; ADR-008, question 1): the same
# floor and the same provider pin as gcp/envs/prod/ and gcp/budget/. Versions and
# syntax: research RS-16.
#
# Principle X: nothing in this repository plans, applies or destroys this
# root. The checks run `tofu init -backend=false -lockfile=readonly` and
# `tofu validate`, without any credential (gcp/tests/static/s14-tofu-validate.sh).
# A person runs it once, with their own rights and the agreement of the project team, as
# gcp/README.md says.

terraform {
  required_version = ">= 1.11.0"

  # The source names the registry of OpenTofu: Renovate looks the versions up
  # there without reading the lock, and S15 refuses any other host (RS-16).
  required_providers {
    google = {
      source  = "registry.opentofu.org/hashicorp/google"
      version = "8.12.0"
    }
  }

  # No backend, on purpose: the state of this root stays on the disk of the
  # person who runs it, in terraform.tfstate next to these files (git ignores
  # it). The bucket that would hold it is the one this root creates, and a
  # state needs its place before the first init: the other roots cannot be
  # initialized until this root has run. S15 refuses a backend block here.
  # The state holds no secret: this root has no ephemeral value and no
  # write-only attribute, only names, identifiers and role grants, and none of
  # them opens anything alone. That is why it is not encrypted either: the
  # encryption block of the other roots needs the Cloud KMS key that this root
  # creates. To keep: losing the file loses the link to the resources, which
  # then have to be imported, and each of them is guarded by prevent_destroy.
}

provider "google" {
  project = var.project_id
  region  = var.region
  # The labels of the root on every resource whose labels field is top level
  # (guide "Provider reference" of google, v8.12.0, read on 2026-12-08).
  default_labels = local.labels
}
