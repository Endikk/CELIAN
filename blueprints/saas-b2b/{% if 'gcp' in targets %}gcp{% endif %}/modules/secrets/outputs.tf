output "db_auth_secret_ids" {
  description = "Secret Manager ids of the keys of the Kubernetes Secret db-auth, read by gcp/k8s/values/secret-provider-class.yaml."
  value       = local.db_auth_secret_names
}
