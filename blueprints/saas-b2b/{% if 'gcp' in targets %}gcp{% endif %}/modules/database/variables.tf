variable "project_id" {
  description = "GCP project that receives the instance."
  type        = string
}

variable "region" {
  description = "Region of the Cloud SQL instance."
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
  description = "Id of the network where the instance takes its private IP (module network, after private service access)."
  type        = string
}

variable "database_tier" {
  description = "Machine tier of the Cloud SQL instance: db-f1-micro, db-g1-small or db-custom-<vcpu>-<memory in MB> with 1 or 2 vCPU."
  type        = string

  # Same bound as the environment root (R-05, R-17). No backslash in the
  # pattern: S15 reads it and tries tiers against it.
  validation {
    condition     = can(regex("^(db-f1-micro|db-g1-small|db-custom-[12]-[0-9]+)$", var.database_tier))
    error_message = "database_tier: db-f1-micro, db-g1-small or db-custom-<vcpu>-<memory in MB> with 1 or 2 vCPU (demo profile, R-17)."
  }
}

variable "availability_type" {
  description = "Availability of the Cloud SQL instance: ZONAL (one zone) or REGIONAL (high availability, a standby in a second zone, twice the price of the instance). The environment root derives it from the load of the project."
  type        = string

  # No default: the load of the project decides it. No backslash in the pattern:
  # S15 reads it and tries values against it.
  validation {
    condition     = can(regex("^(ZONAL|REGIONAL)$", var.availability_type))
    error_message = "availability_type: ZONAL or REGIONAL."
  }
}

variable "database_disk_autoresize_limit_gb" {
  description = "Upper limit, in GB, of the automatic growth of the Cloud SQL disk (R-17)."
  type        = number

  validation {
    condition     = var.database_disk_autoresize_limit_gb == floor(var.database_disk_autoresize_limit_gb) && var.database_disk_autoresize_limit_gb >= 10
    error_message = "database_disk_autoresize_limit_gb: a whole number of GB, 10 at least. 0 would mean no limit."
  }
}

variable "database_retained_backups" {
  description = "Number of automated Cloud SQL backups kept, oldest deleted first."
  type        = number

  validation {
    condition     = var.database_retained_backups == floor(var.database_retained_backups) && var.database_retained_backups >= 1 && var.database_retained_backups <= 365
    error_message = "database_retained_backups: a whole number from 1 to 365."
  }
}

variable "deletion_protection" {
  description = "Both deletion protections of the instance. Leave true; the environment root passes its own variable."
  type        = bool
  default     = true
  nullable    = false
}

variable "existing_database_instance" {
  description = "Name of an existing Cloud SQL for PostgreSQL instance that the module reuses instead of creating one, or null. The database app and its user are still created on it."
  type        = string
  default     = null

  validation {
    condition     = var.existing_database_instance == null || can(regex("^[a-z]([-a-z0-9]{0,61}[a-z0-9])?$", var.existing_database_instance))
    error_message = "existing_database_instance: the name of an instance of the project, lower-case letters, digits and hyphens, starting with a letter; not project:name."
  }
}

# Drawn by the environment root at each run, kept nowhere: it reaches only
# password_wo, never the state nor a plan (ADR-008, condition 3).
variable "db_password" {
  description = "Password of the user app, written only through password_wo."
  type        = string
  sensitive   = true
  ephemeral   = true
}
