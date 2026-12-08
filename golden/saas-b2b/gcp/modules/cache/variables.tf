variable "project_id" {
  description = "GCP project that receives the cache."
  type        = string
}

variable "region" {
  description = "Region of the Memorystore instance and of its connection policy."
  type        = string
}

variable "name_prefix" {
  description = "Prefix of every name, <project>-<env>, computed once by the environment root."
  type        = string
}

variable "labels" {
  description = "Labels of the environment (app, env, managed-by, owner, ttl); the module adds component."
  type        = map(string)
}

variable "network_id" {
  description = "Id of the network where Memorystore creates its endpoint (module network)."
  type        = string
}

variable "subnetwork_id" {
  description = "Id of the subnet where the endpoint takes its address: the subnet of GKE (module network)."
  type        = string
}

variable "deletion_protection" {
  description = "Deletion protection of the instance. Leave true; the environment root passes its own variable."
  type        = bool
  default     = true
  nullable    = false
}
