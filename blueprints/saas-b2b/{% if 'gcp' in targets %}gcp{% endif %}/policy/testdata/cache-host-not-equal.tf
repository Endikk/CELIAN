# Failing case of S15: the host names the primary type, but with !=, so it picks
# every other connection. The string alone is not enough: the type is compared
# for equality.
# package: tofu_memorystore
# expect: output cache_host does not select CONNECTION_TYPE_PRIMARY

resource "google_memorystore_instance" "cache" {
  instance_id        = "demo-cache"
  location           = "europe-west1"
  authorization_mode = "TOKEN_AUTH"
}

output "cache_host" {
  value = one([
    for connection in flatten([
      for endpoint in google_memorystore_instance.cache.endpoints : [
        for item in endpoint.connections : item.psc_auto_connection
      ]
    ]) : connection.ip_address
    if connection.connection_type != "CONNECTION_TYPE_PRIMARY"
  ])
}

output "cache_port" {
  value = google_memorystore_instance.cache.endpoints[0].connections[0].psc_auto_connection[0].port
}

output "cache_server_ca_certs" {
  value = join("\n", flatten([for ca in google_memorystore_instance.cache.managed_server_ca[0].ca_certs : ca.certificates]))
}
