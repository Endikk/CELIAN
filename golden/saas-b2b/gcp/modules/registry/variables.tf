variable "project_id" {
  description = "GCP project that receives the repository."
  type        = string
}

variable "region" {
  description = "Region of the repository."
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
