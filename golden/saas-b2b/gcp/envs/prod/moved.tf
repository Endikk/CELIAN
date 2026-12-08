# The resources of the former flat root, gcp/tofu/, now live in the modules of
# gcp/modules/. A state applied from that root keeps every object: each block
# below moves one address, and nothing is destroyed for the move (OpenTofu,
# "Refactoring" page, v1.13.x, read on 2026-12-08:
# https://opentofu.org/docs/language/modules/develop/refactoring/). The
# first block of a counted resource is the older move, from before the count
# (T166): chained, as that page recommends, so that a state from before T166
# still lands in the module.
#
# What a moved block does not cover: a name that changes. The naming rule of
# gcp/README.md renames the objects, and a new name replaces the object
# (gcp/README.md, "Migrer un état de gcp/tofu").

# Module network.
moved {
  from = google_compute_network.main
  to   = google_compute_network.main[0]
}

moved {
  from = google_compute_network.main[0]
  to   = module.network.google_compute_network.main[0]
}

moved {
  from = google_compute_subnetwork.main
  to   = module.network.google_compute_subnetwork.main
}

moved {
  from = google_compute_global_address.private_services
  to   = module.network.google_compute_global_address.private_services
}

moved {
  from = google_service_networking_connection.private_services
  to   = module.network.google_service_networking_connection.private_services
}

# Module gke.

moved {
  from = google_service_account.nodes
  to   = google_service_account.nodes[0]
}

moved {
  from = google_service_account.nodes[0]
  to   = module.gke.google_service_account.nodes[0]
}

moved {
  from = google_project_iam_member.nodes
  to   = google_project_iam_member.nodes[0]
}

moved {
  from = google_project_iam_member.nodes[0]
  to   = module.gke.google_project_iam_member.nodes[0]
}

moved {
  from = google_container_cluster.main
  to   = google_container_cluster.main[0]
}

moved {
  from = google_container_cluster.main[0]
  to   = module.gke.google_container_cluster.main[0]
}

# Module database.

moved {
  from = google_sql_database_instance.main
  to   = google_sql_database_instance.main[0]
}

moved {
  from = google_sql_database_instance.main[0]
  to   = module.database.google_sql_database_instance.main[0]
}

moved {
  from = google_sql_database.app
  to   = module.database.google_sql_database.app
}

moved {
  from = google_sql_user.app
  to   = module.database.google_sql_user.app
}

# Module cache.

moved {
  from = google_network_connectivity_service_connection_policy.cache
  to   = module.cache.google_network_connectivity_service_connection_policy.cache
}

moved {
  from = google_memorystore_instance.cache
  to   = module.cache.google_memorystore_instance.cache
}

# Module secrets.

moved {
  from = google_secret_manager_secret.db_auth
  to   = module.secrets.google_secret_manager_secret.db_auth
}

moved {
  from = google_secret_manager_secret_version.db_auth_username
  to   = module.secrets.google_secret_manager_secret_version.db_auth_username
}

moved {
  from = google_secret_manager_secret_version.db_auth_password
  to   = module.secrets.google_secret_manager_secret_version.db_auth_password
}

moved {
  from = google_secret_manager_secret_iam_member.db_auth
  to   = module.secrets.google_secret_manager_secret_iam_member.db_auth
}

moved {
  from = google_secret_manager_secret.cache_auth
  to   = google_secret_manager_secret.cache_auth[0]
}

moved {
  from = google_secret_manager_secret.cache_auth[0]
  to   = module.secrets.google_secret_manager_secret.cache_auth[0]
}

moved {
  from = google_secret_manager_secret_iam_member.cache_auth
  to   = module.secrets.google_secret_manager_secret_iam_member.cache_auth
}

# Module registry.

moved {
  from = google_artifact_registry_repository.images
  to   = module.registry.google_artifact_registry_repository.images
}

# Module config_sync.

moved {
  from = google_gke_hub_feature.configmanagement
  to   = module.config_sync.google_gke_hub_feature.configmanagement
}

moved {
  from = google_gke_hub_feature_membership.configmanagement
  to   = module.config_sync.google_gke_hub_feature_membership.configmanagement
}
