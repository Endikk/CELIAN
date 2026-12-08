# The connection of private service access must exist before Cloud SQL takes a
# private IP in the network: the output waits for it, so that a consumer of
# network_id waits too.
output "network_id" {
  description = "Id of the network of the stack, created or read."
  value       = local.network_id
  depends_on  = [google_service_networking_connection.private_services]
}

output "subnetwork_id" {
  description = "Id of the subnet of GKE, with the secondary ranges pods and services."
  value       = google_compute_subnetwork.main.id
}
