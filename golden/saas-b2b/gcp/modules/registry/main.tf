# Artifact Registry, Docker format, immutable tags (ADR-008, scope): a pushed
# tag never points to another image. Who pushes, and from where, is left to
# Q8 (spec 001, plan).

locals {
  labels = merge(var.labels, {
    component = "registry"
  })
}

resource "google_artifact_registry_repository" "images" {
  project       = var.project_id
  location      = var.region
  repository_id = "${var.name_prefix}-registry"
  format        = "DOCKER"
  labels        = local.labels

  docker_config {
    immutable_tags = true
  }
}
