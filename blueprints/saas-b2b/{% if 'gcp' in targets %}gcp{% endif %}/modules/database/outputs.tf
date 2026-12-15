# The host and the CA of the database, created or read, for the manifests of
# gcp/k8s/values/ (research RS-16). The environment root passes them on.

output "database_private_ip" {
  description = "Private IP address of the Cloud SQL instance."
  value       = local.database_private_ip
}

# The provider marks server_ca_cert sensitive (schema at v8.12.0), and a plan
# refuses an output that reads it without the flag. The certificate is public.
output "database_server_ca_cert" {
  description = "PEM of the CA of the Cloud SQL instance."
  value       = local.database_server_ca_cert
  sensitive   = true
}

# Read by the plan tests of the environment root, which derives the value from
# var.load (S55-1). Null for a reused instance: its availability is its
# owner's.
output "availability_type" {
  description = "Availability of the Cloud SQL instance that the module creates, ZONAL or REGIONAL; null for a reused instance."
  value       = one([for instance in google_sql_database_instance.main : instance.settings[0].availability_type])
}

output "user_name" {
  description = "Name of the user of the Secret db-auth."
  value       = google_sql_user.app.name
}
