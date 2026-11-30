# Failing case of S15: the host of the cache is the first connection of the
# instance, whatever its type. An instance without cluster mode has a primary
# endpoint and a reader one: the application writes to the primary.
# package: tofu_memorystore
# expect: output cache_host does not select CONNECTION_TYPE_PRIMARY

resource "google_memorystore_instance" "cache" {
  instance_id        = "demo-cache"
  location           = "europe-west1"
  authorization_mode = "TOKEN_AUTH"
}

output "cache_host" {
  value = google_memorystore_instance.cache.endpoints[0].connections[0].psc_auto_connection[0].ip_address
}

output "cache_port" {
  value = google_memorystore_instance.cache.endpoints[0].connections[0].psc_auto_connection[0].port
}

output "cache_server_ca_certs" {
  value = join("\n", flatten([for ca in google_memorystore_instance.cache.managed_server_ca[0].ca_certs : ca.certificates]))
}
