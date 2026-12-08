output "feature_name" {
  description = "Name of the fleet feature that installs Config Sync."
  value       = google_gke_hub_feature.configmanagement.name
}
