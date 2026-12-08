# What the user copies into the manifests of gcp/k8s/values/ after the first
# apply (research RS-16, "Hôte et CA des services managés"): the host and the
# CA of the database, the host, the port and the CA of the cache. Config Sync
# reads a manifest from Git, and none exists before the apply. None is a
# secret: addresses of the private network and public certificates; no output
# carries a password or a token (S15).
#
# The user reads them with their own credentials, which the state needs to be
# decrypted (ADR-008, condition 2), and writes them into the manifests in a
# pull request that the security reviewer and the owner of the project review.

output "database_private_ip" {
  description = "Private IP address of the Cloud SQL instance: DATABASE_HOST of gcp/k8s/values/app-config.yaml."
  value       = module.database.database_private_ip
}

# Sensitive in the module, as the provider marks server_ca_cert. The
# certificate is public: `tofu output -raw database_server_ca_cert` prints it.
output "database_server_ca_cert" {
  description = "PEM of the CA of the Cloud SQL instance: database-ca.pem of gcp/k8s/values/app-ca.yaml."
  value       = module.database.database_server_ca_cert
  sensitive   = true
}

output "cache_host" {
  description = "IP address of the primary endpoint of Memorystore: CACHE_HOST of gcp/k8s/values/app-config.yaml."
  value       = module.cache.cache_host
}

output "cache_port" {
  description = "Port of the primary endpoint of Memorystore: CACHE_PORT of gcp/k8s/values/app-config.yaml."
  value       = module.cache.cache_port
}

output "cache_server_ca_certs" {
  description = "PEM of every CA of the Memorystore instance: cache-ca.pem of gcp/k8s/values/app-ca.yaml."
  value       = module.cache.cache_server_ca_certs
}
