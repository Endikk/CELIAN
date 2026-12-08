# Provider requirements of the module. The versions are pinned once, by the
# environment root that calls it (gcp/envs/prod/providers.tf) and its lock;
# the module only names the source, on the registry of OpenTofu (RS-16).
terraform {
  required_version = ">= 1.11.0"

  required_providers {
    google = {
      source = "registry.opentofu.org/hashicorp/google"
    }
  }
}
