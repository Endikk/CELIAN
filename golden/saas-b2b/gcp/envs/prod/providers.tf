# OpenTofu settings of the environment root (ADR-008): providers pinned by
# version and by .terraform.lock.hcl. Versions and syntax: research RS-16. The
# modules of gcp/modules/ only name the source; the versions are pinned here.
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
}

# default_labels: the labels of the environment on every resource whose labels
# field is top level (provider google, guide "Provider reference" at v8.12.0,
# read on 2026-12-08:
# https://github.com/hashicorp/terraform-provider-google/blob/v8.12.0/website/docs/guides/provider_reference.html.markdown).
# The modules still write local.labels, which adds component, and Cloud SQL
# needs it written: its labels sit in settings.user_labels.
provider "google" {
  project        = var.project_id
  region         = var.region
  default_labels = local.labels
}
