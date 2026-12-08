output "fleet_membership_id" {
  description = "Fleet membership of the cluster, created or read: where Config Sync is installed."
  value       = local.cluster_fleet.membership_id
}

output "fleet_membership_location" {
  description = "Location of the fleet membership of the cluster."
  value       = local.cluster_fleet.membership_location
}
