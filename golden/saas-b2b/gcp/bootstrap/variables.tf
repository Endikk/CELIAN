# Inputs of the bootstrap root (T162). No default for what depends on the
# project or the repository of the user: `tofu validate` needs no value.

variable "project_id" {
  description = "Existing GCP project that receives the stack, with a billing account linked. This root creates no project."
  type        = string
}

variable "region" {
  description = "Region of the state bucket and of the Cloud KMS key ring, the one of the stack (gcp/envs/prod/)."
  type        = string
}

variable "name" {
  description = "Short name of the project, the same as in gcp/envs/<env>/. The key ring, the pool, the account and the bucket are named <name>-<env>-<component>."
  type        = string

  # The longest derived name, "<name>-<env>-plan", must fit the 30 characters of a
  # service account id, which starts with a letter.
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,18}[a-z0-9]$", var.name))
    error_message = "name: 4 to 20 characters, lower-case letters, digits and hyphens, starting with a letter."
  }
}

# The environment that this bootstrap serves, the folder of gcp/envs/. It
# enters every name (gcp/README.md, "Règles de gestion"), so it stays short:
# <name>-<env>-plan must fit the 30 characters of a service account id.
variable "env" {
  description = "Environment of the project, as in gcp/envs/<env>: 2 to 4 lower-case letters or digits."
  type        = string
  default     = "prod"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{1,3}$", var.env))
    error_message = "env: 2 to 4 lower-case letters or digits, starting with a letter, as the folder of gcp/envs/."
  }
}

# ADR-008, condition 1: the CI is identified by the numeric ids that GitHub
# writes in its tokens, never by a name that a third party could take over
# after a rename. Each value is interpolated in a CEL condition: the
# validation blocks keep a quote from rewriting that expression.

variable "github_repository_id" {
  description = "Numeric id of the GitHub repository whose plan job may impersonate the plan account."
  type        = string

  validation {
    condition     = can(regex("^[0-9]+$", var.github_repository_id))
    error_message = "github_repository_id: digits only, the id that GitHub gives the repository."
  }
}

variable "github_repository_owner_id" {
  description = "Numeric id of the GitHub account or organization that owns the repository."
  type        = string

  validation {
    condition     = can(regex("^[0-9]+$", var.github_repository_owner_id))
    error_message = "github_repository_owner_id: digits only, the id that GitHub gives the owner."
  }
}

variable "github_environment" {
  description = "Name of the GitHub environment that the plan job names, for example gcp-plan. The token carries it, and the environment holds the required reviewers."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$", var.github_environment))
    error_message = "github_environment: 64 characters at most, letters, digits, dots, hyphens and underscores, without quotes or spaces."
  }
}

variable "plan_reader_extra_roles" {
  description = "Read roles to add to the plan account after a first plan answered 403, for example the one of Compute Engine networks. Only viewer and reader roles are accepted."
  type        = list(string)
  default     = []

  # A write role never enters through this list: the plan account reads. The
  # pattern accepts a role whose last word ends in viewer, Viewer or reader.
  # S15 also refuses any role outside its closed list in the HCL, so that a
  # role written in a file goes through a reviewed change of the policy. No
  # backslash in the pattern: S15 reads it.
  validation {
    condition     = alltrue([for role in var.plan_reader_extra_roles : can(regex("^roles/[A-Za-z0-9]+[.][A-Za-z0-9]*([vV]iewer|[rR]eader)$", role))])
    error_message = "plan_reader_extra_roles: only roles/<service>.<name>viewer, Viewer or reader roles."
  }
}
