# What the user copies into the manifests of gcp/k8s/values/ after the first
# apply (research RS-16, "Hôte et CA des services managés"): the host and the
# CA of the database. Config Sync reads a manifest from Git, and neither exists
# before the apply. Neither is a secret, an address of the private network and
# a public certificate; no output carries a password or a token (S15).
#
# The user reads them with their own credentials, which the state needs to be
# decrypted (ADR-008, condition 2), and writes them into the manifests in a
# pull request that [SECU] and the owner of the project review.
#
# The cache joins by the same road (tasks.md, gap 87 of main, gap 601): its
# host, its port and its CA. No token: S15 refuses an output that carries it.

output "database_private_ip" {
  description = "Private IP address of the Cloud SQL instance: DATABASE_HOST of gcp/k8s/values/app-config.yaml."
  value       = google_sql_database_instance.main.private_ip_address
}

# The provider marks server_ca_cert sensitive (schema at v8.12.0), and a plan
# refuses an output that reads it without the flag. The certificate is public:
# `tofu output -raw database_server_ca_cert` prints it.
output "database_server_ca_cert" {
  description = "PEM of the CA of the Cloud SQL instance: database-ca.pem of gcp/k8s/values/app-ca.yaml."
  value       = google_sql_database_instance.main.server_ca_cert[0].cert
  sensitive   = true
}

# The connections of the instance, flat: an instance without cluster mode has
# a primary endpoint, which directs traffic to the primary node, and a reader
# one (Google, Memorystore for Valkey, product overview, read on 2026-11-30).
# The provider marks discovery_endpoints deprecated and not populated with the
# auto-created endpoints (page of the resource at v8.12.0), so the connections
# are read, and the primary one is picked by its type. `one` fails the plan if
# two connections claim to be primary, and gives null if none does: the
# apply is the first place where the list is seen (research RS-11).
#
# The expression is written in each output and not in a local: S15 reads the
# value of the output to check that it reads the instance and picks the
# primary connection.
output "cache_host" {
  description = "IP address of the primary endpoint of Memorystore: CACHE_HOST of gcp/k8s/values/app-config.yaml."
  value = one([
    for connection in flatten([
      for endpoint in google_memorystore_instance.cache.endpoints : [
        for item in endpoint.connections : item.psc_auto_connection
      ]
    ]) : connection.ip_address
    if connection.connection_type == "CONNECTION_TYPE_PRIMARY"
  ])
}

output "cache_port" {
  description = "Port of the primary endpoint of Memorystore: CACHE_PORT of gcp/k8s/values/app-config.yaml."
  value = one([
    for connection in flatten([
      for endpoint in google_memorystore_instance.cache.endpoints : [
        for item in endpoint.connections : item.psc_auto_connection
      ]
    ]) : connection.port
    if connection.connection_type == "CONNECTION_TYPE_PRIMARY"
  ])
}

# The CA of the instance is public, and the provider does not mark it
# sensitive (schema of google_memorystore_instance at v8.12.0): all the
# certificates of every CA that the instance lists, one after the other, for
# cache-ca.pem of gcp/k8s/values/app-ca.yaml. A new CA joins the list about
# five years before the current one ends (tasks.md, gap 602).
output "cache_server_ca_certs" {
  description = "PEM of every CA of the Memorystore instance: cache-ca.pem of gcp/k8s/values/app-ca.yaml."
  value = join("\n", flatten([
    for ca in google_memorystore_instance.cache.managed_server_ca[0].ca_certs : ca.certificates
  ]))
}
