variable "project_id" {
  description = "GCP project that receives the cluster."
  type        = string
}

variable "region" {
  description = "Region of the regional cluster."
  type        = string
}

variable "name_prefix" {
  description = "Prefix of every name, <project>-<env>, computed once by the environment root. 25 characters at most: the id of the node account adds -gke and holds 30."
  type        = string

  validation {
    condition     = length(var.name_prefix) <= 25
    error_message = "name_prefix: 25 characters at most, so that <name_prefix>-gke fits the 30 characters of a service account id."
  }
}

variable "labels" {
  description = "Labels of the environment (app, env, managed-by, owner, ttl); the module adds component."
  type        = map(string)
}

variable "kubernetes_minor" {
  description = "Minimum Kubernetes minor of the control plane, such as 1.36, read from platform.yaml by the environment root."
  type        = string

  validation {
    condition     = can(regex("^[0-9]+[.][0-9]+$", var.kubernetes_minor))
    error_message = "kubernetes_minor: a minor such as 1.36."
  }
}

variable "network_id" {
  description = "Id of the network of the stack (module network)."
  type        = string
}

variable "subnetwork_id" {
  description = "Id of the subnet with the secondary ranges pods and services (module network)."
  type        = string
}

variable "deletion_protection" {
  description = "Deletion protection of the cluster. Leave true; the environment root passes its own variable."
  type        = bool
  default     = true
  nullable    = false
}

variable "existing_cluster" {
  description = "Name of an existing regional GKE cluster, in var.region, that the module reuses instead of creating one, or null. It must have the secret sync on and be in a fleet."
  type        = string
  default     = null

  validation {
    condition     = var.existing_cluster == null || can(regex("^[a-z]([-a-z0-9]{0,61}[a-z0-9])?$", var.existing_cluster))
    error_message = "existing_cluster: the name of a cluster of var.region, lower-case letters, digits and hyphens, starting with a letter; not a path."
  }
}
