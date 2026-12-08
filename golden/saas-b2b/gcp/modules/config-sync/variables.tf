variable "project_id" {
  description = "GCP project of the fleet."
  type        = string
}

variable "labels" {
  description = "Labels of the environment (app, env, managed-by, owner, ttl); the module adds component."
  type        = map(string)
}

variable "membership_id" {
  description = "Fleet membership of the cluster (module gke)."
  type        = string
}

variable "membership_location" {
  description = "Location of the fleet membership of the cluster (module gke)."
  type        = string
}
