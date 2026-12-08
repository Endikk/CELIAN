output "repository_id" {
  description = "Id of the Docker repository: <region>-docker.pkg.dev/<project>/<repository_id>/<image>."
  value       = google_artifact_registry_repository.images.repository_id
}
