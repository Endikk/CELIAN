# Failing case of S15: a name that does not start with <projet>-<env>.
# package: tofu_conventions
# expect: repository_id is '${var.name}', outside <projet>-<env>-<brique>

resource "google_artifact_registry_repository" "images" {
  repository_id = var.name
  labels        = local.labels
}
