variable "project_id" {
  description = "GCP project that receives the network."
  type        = string
}

variable "region" {
  description = "Region of the subnet."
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

variable "existing_network" {
  description = "Name of an existing VPC network that the module reuses instead of creating one, or null."
  type        = string
  default     = null

  validation {
    condition     = var.existing_network == null || can(regex("^[a-z]([-a-z0-9]{0,61}[a-z0-9])?$", var.existing_network))
    error_message = "existing_network: the name of a network of the project, lower-case letters, digits and hyphens, starting with a letter; not a path."
  }
}
