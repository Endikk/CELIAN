# Failing case of S15: a provider that does not label by default.
# package: tofu_conventions
# expect: provider google has no default_labels = local.labels

provider "google" {
  project = var.project_id
}
