variable "project_id" {
  description = "GCP project that holds the secrets."
  type        = string
}

variable "region" {
  description = "Region of the one replica of each secret: the region of the cluster (ADR-007, question 3)."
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

variable "app_namespace" {
  description = "Kubernetes namespace of the application, part of the only principal that reads the secrets."
  type        = string

  validation {
    condition     = can(regex("^[a-z]([-a-z0-9]{0,61}[a-z0-9])?$", var.app_namespace))
    error_message = "app_namespace: 63 characters at most, lower-case letters, digits and hyphens, starting with a letter."
  }
}

variable "app_service_account" {
  description = "Kubernetes service account of the application, the only reader of its secrets."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]([-a-z0-9.]{0,251}[a-z0-9])?$", var.app_service_account))
    error_message = "app_service_account: 253 characters at most, lower-case letters, digits, hyphens and dots, starting and ending with a letter or a digit."
  }
}

variable "existing_secrets" {
  description = "True when the three secrets of the stack already exist in the project: the module reads them instead of creating them. Their access and their versions stay managed here."
  type        = bool
  default     = false
  nullable    = false
}

variable "db_username" {
  description = "Name of the database user, written into the secret <project>-<env>-db-auth-username."
  type        = string
}

# Drawn by the environment root at each run, kept nowhere: it reaches only
# secret_data_wo, never the state nor a plan (ADR-008, condition 3).
variable "db_password" {
  description = "Password of the database user, written only through secret_data_wo."
  type        = string
  sensitive   = true
  ephemeral   = true
}
