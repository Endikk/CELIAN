# Plan tests of the gcp layer, without any Google Cloud account (spec 001,
# T165). Every run is `command = plan` and every provider is mocked: no
# credential is read and no call leaves the machine, so these tests honour
# principle X. S40 (gcp/tests/static/s40-tofu-test.sh) runs them, refuses a
# `command = apply` in this folder or at the root of the module, and checks that each key assertion fails
# on a copy of the layer where its value is turned over. Most runs plan the
# module they check (a `module` block in the run, tofu test page): an
# assertion reads the resources of the module under test, which the
# environment root does not show. The runs without a `module` block plan the
# root itself, and read a module through its outputs only.
#
# What this proves: the values that the HCL sends to the provider, and the
# shape of the plan. What it does not prove: that Google accepts them, that an
# API is enabled in time, that IAM has propagated, that a quota holds. The
# mocks generate computed attributes; the few that the provider validates or
# the outputs index are given a value below, none of them a configuration
# value (OpenTofu does not let a mock change one).
#
# Mocks: OpenTofu 1.13, tofu test page, read on 2026-12-01
# (https://opentofu.org/docs/cli/commands/test/). Nothing here uses override_*
# on a configured field, which only 1.14 allows.

mock_provider "google" {
  # The provider checks the format of these ids against a regular
  # expression, and the random string that a mock draws does not match.
  mock_resource "google_compute_network" {
    defaults = {
      id = "projects/celian-test-project/global/networks/demo"
    }
  }

  mock_resource "google_service_account" {
    defaults = {
      name = "projects/celian-test-project/serviceAccounts/demo-ci@celian-test-project.iam.gserviceaccount.com"
    }
  }

  # Indexed by outputs.tf, which reads the CA of the instance.
  mock_resource "google_sql_database_instance" {
    defaults = {
      server_ca_cert = [{
        cert             = "mock-certificate"
        common_name      = "mock"
        create_time      = "2026-01-01T00:00:00Z"
        expiration_time  = "2036-01-01T00:00:00Z"
        sha1_fingerprint = "mock"
      }]
    }
  }

  mock_resource "google_memorystore_instance" {
    defaults = {
      managed_server_ca = [{ ca_certs = [{ certificates = ["mock-certificate"] }] }]
    }
  }
}

mock_provider "random" {}

# The inputs of the environment root and those that it computes for the
# modules: a run reads the ones its module declares, and OpenTofu leaves the
# others aside.
variables {
  project_id                        = "celian-test-project"
  region                            = "europe-west9"
  name                              = "demo"
  state_encryption_key              = "projects/celian-test-project/locations/europe-west9/keyRings/test-ring/cryptoKeys/test-key"
  database_tier                     = "db-f1-micro"
  availability_type                 = "ZONAL"
  load                              = "small"
  database_disk_autoresize_limit_gb = 20
  database_retained_backups         = 3
  owner                             = "test"
  ttl                               = "2026-12-31"
  app_namespace                     = "app"
  app_service_account               = "api"

  name_prefix      = "demo-prod"
  labels           = { app = "demo", env = "prod", managed-by = "opentofu", owner = "test", ttl = "2026-12-31" }
  kubernetes_minor = "1.36"
  network_id       = "projects/celian-test-project/global/networks/demo-prod-network"
  subnetwork_id    = "projects/celian-test-project/regions/europe-west9/subnetworks/demo-prod-network-europe-west9"
  db_username      = "app"
  db_password      = "mock"
}

run "cloud_sql_is_encrypted_private_and_protected" {
  command = plan

  module {
    source = "../../modules/database"
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].ip_configuration[0].ssl_mode == "ENCRYPTED_ONLY"
    error_message = "Cloud SQL must refuse unencrypted connections (ssl_mode ENCRYPTED_ONLY)."
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].ip_configuration[0].server_ca_mode == "GOOGLE_MANAGED_INTERNAL_CA"
    error_message = "Cloud SQL must use the CA of its own instance, the one VerifyCA checks."
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].ip_configuration[0].ipv4_enabled == false
    error_message = "Cloud SQL must have no public IPv4 address."
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].ip_configuration[0].private_network == var.network_id
    error_message = "Cloud SQL must sit on the private network of the stack."
  }

  assert {
    condition     = google_sql_database_instance.main[0].deletion_protection == true && google_sql_database_instance.main[0].settings[0].deletion_protection_enabled == true
    error_message = "Both deletion protections of Cloud SQL must be on by default."
  }

  assert {
    condition     = startswith(google_sql_database_instance.main[0].database_version, "POSTGRES_")
    error_message = "Cloud SQL must be a PostgreSQL instance."
  }

  assert {
    condition     = google_sql_database_instance.main[0].name == "demo-prod-database" && google_sql_database_instance.main[0].settings[0].user_labels["component"] == "database"
    error_message = "Cloud SQL must be named <name>-<env>-database and carry the label component."
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].disk_autoresize == true && google_sql_database_instance.main[0].settings[0].disk_autoresize_limit == 20
    error_message = "The Cloud SQL disk must grow up to the limit of the variable, never without limit."
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].availability_type == var.availability_type && var.availability_type == "ZONAL"
    error_message = "A small or medium load must keep Cloud SQL in a single zone (availability_type ZONAL)."
  }

  assert {
    condition     = google_sql_user.app.password == null && google_sql_user.app.password_wo_version == 1
    error_message = "The database password must go through password_wo, never through password."
  }
}

run "cache_requires_token_and_tls" {
  command = plan

  module {
    source = "../../modules/cache"
  }

  assert {
    condition     = google_memorystore_instance.cache.authorization_mode == "TOKEN_AUTH"
    error_message = "The cache must require a token (authorization_mode TOKEN_AUTH)."
  }

  assert {
    condition     = google_memorystore_instance.cache.transit_encryption_mode == "SERVER_AUTHENTICATION"
    error_message = "The cache must serve TLS (transit_encryption_mode SERVER_AUTHENTICATION)."
  }

  assert {
    condition     = google_memorystore_instance.cache.server_ca_mode == "GOOGLE_MANAGED_PER_INSTANCE_CA"
    error_message = "The cache must use the CA of its own instance."
  }

  assert {
    condition     = google_memorystore_instance.cache.deletion_protection_enabled == true
    error_message = "The deletion protection of the cache must be on by default."
  }

  assert {
    condition     = google_memorystore_instance.cache.shard_count == 1 && google_memorystore_instance.cache.replica_count == 0 && google_memorystore_instance.cache.node_type == "SHARED_CORE_NANO"
    error_message = "The cache must stay one shard, no replica, the smallest node."
  }

  assert {
    condition     = google_network_connectivity_service_connection_policy.cache.psc_config[0].limit == "2"
    error_message = "The service connection policy of the cache must allow two connections, no more."
  }
}

run "no_secret_value_reaches_the_state" {
  command = plan

  module {
    source = "../../modules/secrets"
  }

  assert {
    condition     = google_secret_manager_secret_version.db_auth_password.secret_data == null && google_secret_manager_secret_version.db_auth_username.secret_data == null
    error_message = "A secret version must not use secret_data: it lands in the state in clear."
  }

  assert {
    condition     = google_secret_manager_secret_version.db_auth_password.secret_data_wo_version == "1" && google_secret_manager_secret_version.db_auth_username.secret_data_wo_version == "1"
    error_message = "Each secret version must send its value through secret_data_wo, with a version number."
  }

  assert {
    condition     = alltrue([for key, secret in google_secret_manager_secret.db_auth : secret.secret_id == "demo-prod-db-auth-${key}"]) && google_secret_manager_secret.cache_auth[0].secret_id == "demo-prod-cache-auth-password"
    error_message = "The secrets must be named <name>-<env>-db-auth-username, <name>-<env>-db-auth-password and <name>-<env>-cache-auth-password."
  }
}

run "secrets_are_regional_and_read_one_by_one" {
  command = plan

  module {
    source = "../../modules/secrets"
  }

  assert {
    condition     = alltrue([for secret in google_secret_manager_secret.db_auth : secret.replication[0].user_managed[0].replicas[0].location == "europe-west9"]) && google_secret_manager_secret.cache_auth[0].replication[0].user_managed[0].replicas[0].location == "europe-west9"
    error_message = "Each secret must have one replica, in the region of the cluster."
  }

  assert {
    condition = alltrue([
      for member in google_secret_manager_secret_iam_member.db_auth :
      member.role == "roles/secretmanager.secretAccessor" && endswith(member.member, "/ns/app/sa/api")
    ])
    error_message = "Each db-auth secret must be readable by the Workload Identity principal of the application only."
  }

  assert {
    condition     = google_secret_manager_secret_iam_member.cache_auth.role == "roles/secretmanager.secretAccessor" && endswith(google_secret_manager_secret_iam_member.cache_auth.member, "/ns/app/sa/api")
    error_message = "The cache-auth secret must be readable by the Workload Identity principal of the application only."
  }
}

run "network_is_private" {
  command = plan

  module {
    source = "../../modules/network"
  }

  assert {
    condition     = google_compute_subnetwork.main.private_ip_google_access == true
    error_message = "The subnet must reach Google APIs through Private Google Access: the nodes have no NAT."
  }

  assert {
    condition     = google_compute_network.main[0].auto_create_subnetworks == false
    error_message = "The network must not create a subnet in each region."
  }

  assert {
    condition     = google_compute_global_address.private_services.purpose == "VPC_PEERING" && google_compute_global_address.private_services.address_type == "INTERNAL"
    error_message = "Cloud SQL must reach the network through an internal peering range."
  }

  assert {
    condition     = google_compute_network.main[0].name == "demo-prod-network" && google_compute_global_address.private_services.labels["component"] == "network"
    error_message = "The network must be named <name>-<env>-network, and its labelled objects carry the label component."
  }
}

run "cluster_is_private_and_protected" {
  command = plan

  module {
    source = "../../modules/gke"
  }

  assert {
    condition     = google_container_cluster.main[0].private_cluster_config[0].enable_private_nodes == true
    error_message = "The nodes of the cluster must be private."
  }

  assert {
    condition     = google_container_cluster.main[0].control_plane_endpoints_config[0].ip_endpoints_config[0].enabled == false
    error_message = "The control plane must have no IP endpoint."
  }

  assert {
    condition     = google_container_cluster.main[0].deletion_protection == true
    error_message = "The cluster must have deletion protection on by default."
  }

  assert {
    condition     = google_container_cluster.main[0].name == "demo-prod-gke" && google_service_account.nodes[0].account_id == "demo-prod-gke" && google_container_cluster.main[0].resource_labels["component"] == "gke"
    error_message = "The cluster and its node account must be named <name>-<env>-gke, and the cluster carry the label component."
  }
}

# The runs of the database module receive availability_type by hand. These two
# plan the environment root, which derives it from the load, and read what the
# instance receives through the output of the module (S55-1): a value written
# in place of the derivation in main.tf fails one of them. The tier is a
# dedicated one in both, so that the precondition on shared-core tiers does
# not stop the plan before the assertion runs. They come before the other runs
# of the root: with REGIONAL written in main.tf, that precondition stops
# project_bounds_hold, which plans the shared-core tier of the file, with an
# error, and OpenTofu skips the runs that follow an error.
run "root_keeps_cloud_sql_zonal_for_a_small_load" {
  command = plan

  variables {
    load          = "small"
    database_tier = "db-custom-2-7680"
  }

  assert {
    condition     = module.database.availability_type == "ZONAL"
    error_message = "The environment root must keep Cloud SQL in a single zone for a small load (availability_type ZONAL)."
  }
}

run "root_gives_cloud_sql_high_availability_for_a_large_load" {
  command = plan

  variables {
    load          = "large"
    database_tier = "db-custom-2-7680"
  }

  assert {
    condition     = module.database.availability_type == "REGIONAL"
    error_message = "The environment root must give Cloud SQL high availability for a large load (availability_type REGIONAL)."
  }
}

run "project_bounds_hold" {
  command = plan

  assert {
    condition     = alltrue([for service in google_project_service.apis : service.disable_on_destroy == false])
    error_message = "No API may be disabled at destroy: other resources of the project use them."
  }

  assert {
    condition     = length(google_project_service.apis) == 16
    error_message = "The root enables 16 APIs: a change to that number is a change to the quota surface, review it."
  }

  assert {
    condition     = google_cloud_quotas_quota_preference.cpus.dimensions["region"] == var.region && google_cloud_quotas_quota_preference.cpus.quota_config[0].preferred_value > 0
    error_message = "The quota preference must target the region of the layer with a positive value."
  }

  assert {
    condition     = google_cloud_quotas_quota_preference.cpus.ignore_safety_checks != "QUOTA_DECREASE_BELOW_USAGE"
    error_message = "The quota preference must never ignore the usage check: a quota cannot fall under what already runs."
  }
}

run "short_name_is_rejected" {
  command = plan

  variables {
    name = "x"
  }

  expect_failures = [var.name]
}

run "unbounded_disk_is_rejected" {
  command = plan

  variables {
    database_disk_autoresize_limit_gb = 0
  }

  expect_failures = [var.database_disk_autoresize_limit_gb]
}

# The load of the project (decision of 2026-12-09): large gives Cloud SQL high
# availability, and a shared-core tier, out of the SLA, is refused with it.
# Sources, read on 2026-12-09: https://cloud.google.com/sql/sla and
# https://docs.cloud.google.com/sql/docs/postgres/high-availability.
run "cloud_sql_is_regional_for_a_large_load" {
  command = plan

  module {
    source = "../../modules/database"
  }

  variables {
    availability_type = "REGIONAL"
    database_tier     = "db-custom-2-7680"
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].availability_type == "REGIONAL"
    error_message = "A large load must give Cloud SQL high availability (availability_type REGIONAL)."
  }
}

run "high_availability_refuses_a_shared_core_tier" {
  command = plan

  module {
    source = "../../modules/database"
  }

  variables {
    availability_type = "REGIONAL"
    database_tier     = "db-f1-micro"
  }

  expect_failures = [google_sql_database_instance.main]
}

run "unknown_availability_is_rejected" {
  command = plan

  module {
    source = "../../modules/database"
  }

  variables {
    availability_type = "HA"
  }

  expect_failures = [var.availability_type]
}

run "unknown_load_is_rejected" {
  command = plan

  variables {
    load = "huge"
  }

  expect_failures = [var.load]
}
