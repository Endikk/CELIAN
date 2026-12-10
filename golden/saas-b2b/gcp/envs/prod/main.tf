# The prod environment of the gcp layer: the values of the environment,
# computed once, and the calls of the modules of gcp/modules/. The management
# rules (names, labels, variables) are in gcp/README.md and S15 checks them
# (gcp/policy/tofu_conventions.rego).

locals {
  # The environment of this folder. It enters every name, so it stays short:
  # the id of a service account holds 30 characters, and <name>-<env>-gke
  # must fit with a name of 20.
  env = "prod"

  # Naming rule: <project>-<env>-<component>. Every module builds its names
  # from this prefix and nothing else.
  name_prefix = "${var.name}-${local.env}"

  # Values shared with the local layer, read from the single file that holds
  # them (spec 001, data-model, "Valeurs partagées"). Test S21 keeps this layer
  # on them: the Kubernetes minor of the cluster (ADR-004, version rule) and the
  # Postgres major of Cloud SQL (ADR-012, condition 5).
  platform = yamldecode(file("${path.module}/../../../platform.yaml"))

  # Labels of every resource that takes them: app, env and managed-by, with
  # the owner and the ttl of R-05. Each module adds component. S15 refuses a
  # resource without them.
  labels = merge(
    {
      app        = var.name
      env        = local.env
      managed-by = "opentofu"
    },
    {
      owner = var.owner
      ttl   = var.ttl
    },
  )
}

# 40 alphanumeric characters, as on the local layer (contracts/secrets.md).
# Ephemeral: drawn at each run, kept nowhere. Only the runs that raise a
# *_wo_version send it, to the user of the database and to its secret.
ephemeral "random_password" "db_auth" {
  length  = 40
  special = false
}

module "network" {
  source = "../../modules/network"

  project_id       = var.project_id
  region           = var.region
  name_prefix      = local.name_prefix
  labels           = local.labels
  existing_network = var.existing_network

  depends_on = [google_project_service.apis]
}

module "gke" {
  source = "../../modules/gke"

  project_id          = var.project_id
  region              = var.region
  name_prefix         = local.name_prefix
  labels              = local.labels
  kubernetes_minor    = local.platform.kubernetes_minor
  network_id          = module.network.network_id
  subnetwork_id       = module.network.subnetwork_id
  deletion_protection = var.deletion_protection
  existing_cluster    = var.existing_cluster

  depends_on = [google_project_service.apis]
}

module "database" {
  source = "../../modules/database"

  project_id                        = var.project_id
  region                            = var.region
  name_prefix                       = local.name_prefix
  labels                            = local.labels
  network_id                        = module.network.network_id
  database_tier                     = var.database_tier
  availability_type                 = var.load == "large" ? "REGIONAL" : "ZONAL"
  database_disk_autoresize_limit_gb = var.database_disk_autoresize_limit_gb
  database_retained_backups         = var.database_retained_backups
  deletion_protection               = var.deletion_protection
  existing_database_instance        = var.existing_database_instance
  db_password                       = ephemeral.random_password.db_auth.result
}

module "cache" {
  source = "../../modules/cache"

  project_id          = var.project_id
  region              = var.region
  name_prefix         = local.name_prefix
  labels              = local.labels
  network_id          = module.network.network_id
  subnetwork_id       = module.network.subnetwork_id
  deletion_protection = var.deletion_protection

  depends_on = [google_project_service.apis]
}

module "secrets" {
  source = "../../modules/secrets"

  project_id          = var.project_id
  region              = var.region
  name_prefix         = local.name_prefix
  labels              = local.labels
  app_namespace       = var.app_namespace
  app_service_account = var.app_service_account
  existing_secrets    = var.existing_secrets
  db_username         = module.database.user_name
  db_password         = ephemeral.random_password.db_auth.result

  depends_on = [google_project_service.apis]
}

module "registry" {
  source = "../../modules/registry"

  project_id  = var.project_id
  region      = var.region
  name_prefix = local.name_prefix
  labels      = local.labels

  depends_on = [google_project_service.apis]
}

module "config_sync" {
  source = "../../modules/config-sync"

  project_id          = var.project_id
  labels              = local.labels
  membership_id       = module.gke.fleet_membership_id
  membership_location = module.gke.fleet_membership_location

  depends_on = [google_project_service.apis]
}
