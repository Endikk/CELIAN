# Plan tests of the gcp root, without any Google Cloud account (spec 001,
# T165). Every run is `command = plan` and every provider is mocked: no
# credential is read and no call leaves the machine, so these tests honour
# principle X. S35 (gcp/tests/static/s35-tofu-test.sh) runs them, refuses a
# `command = apply` in this folder, and checks that each key assertion fails
# on a copy of the root where its value is turned over.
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

# Obviously fake values: no real project, key or repository identifier.
# state_encryption_key sits in the encryption block, which `tofu test` wants
# a value for (tofu test page, read on 2026-12-01); it passes the regular
# expression of variables.tf and names no key.
variables {
  project_id                        = "celian-test-project"
  region                            = "europe-west9"
  name                              = "demo"
  state_encryption_key              = "projects/celian-test-project/locations/europe-west9/keyRings/test-ring/cryptoKeys/test-key"
  database_tier                     = "db-f1-micro"
  database_disk_autoresize_limit_gb = 20
  database_retained_backups         = 3
  owner                             = "test"
  env                               = "demo"
  ttl                               = "2026-12-31"
  github_repository_id              = "1111"
  github_repository_owner_id        = "2222"
  github_ref                        = "refs/heads/main"
  app_namespace                     = "app"
  app_service_account               = "api"
}

run "cloud_sql_is_encrypted_private_and_protected" {
  command = plan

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
    condition     = google_sql_database_instance.main[0].settings[0].ip_configuration[0].private_network == google_compute_network.main[0].id
    error_message = "Cloud SQL must sit on the private network of the root."
  }

  assert {
    condition     = google_sql_database_instance.main[0].deletion_protection == true && google_sql_database_instance.main[0].settings[0].deletion_protection_enabled == true
    error_message = "Both deletion protections of Cloud SQL must be on by default."
  }

  assert {
    condition     = startswith(google_sql_database_instance.main[0].database_version, "POSTGRES_")
    error_message = "Cloud SQL must be a PostgreSQL instance."
  }
}

run "cache_requires_token_and_tls" {
  command = plan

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
}

run "no_secret_value_reaches_the_state" {
  command = plan

  # The values travel through write-only attributes, which OpenTofu never
  # stores. The plain attributes that would store them stay unset, and a
  # version number is set so that the write-only value is sent.
  assert {
    condition     = google_secret_manager_secret_version.db_auth_password.secret_data == null && google_secret_manager_secret_version.db_auth_username.secret_data == null
    error_message = "A secret version must not use secret_data: it lands in the state in clear."
  }

  assert {
    condition     = google_secret_manager_secret_version.db_auth_password.secret_data_wo_version == "1" && google_secret_manager_secret_version.db_auth_username.secret_data_wo_version == "1"
    error_message = "Each secret version must send its value through secret_data_wo, with a version number."
  }

  assert {
    condition     = google_sql_user.app.password == null && google_sql_user.app.password_wo_version == 1
    error_message = "The database password must go through password_wo, never through password."
  }

  assert {
    condition     = alltrue([for key, secret in google_secret_manager_secret.db_auth : secret.secret_id == "demo-db-auth-${key}"])
    error_message = "The db-auth secrets must be named <name>-db-auth-username and <name>-db-auth-password."
  }
}

run "secrets_are_regional_and_read_one_by_one" {
  command = plan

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

  assert {
    condition     = google_container_cluster.main[0].private_cluster_config[0].enable_private_nodes == true
    error_message = "The nodes of the cluster must be private."
  }

  assert {
    condition     = google_container_cluster.main[0].control_plane_endpoints_config[0].ip_endpoints_config[0].enabled == false
    error_message = "The control plane must have no IP endpoint."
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
}

run "quota_and_cost_bounds_hold" {
  command = plan

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].disk_autoresize == true && google_sql_database_instance.main[0].settings[0].disk_autoresize_limit == 20
    error_message = "The Cloud SQL disk must grow up to the limit of the variable, never without limit."
  }

  assert {
    condition     = google_memorystore_instance.cache.shard_count == 1 && google_memorystore_instance.cache.replica_count == 0 && google_memorystore_instance.cache.node_type == "SHARED_CORE_NANO"
    error_message = "The cache must stay one shard, no replica, the smallest node."
  }

  assert {
    condition     = google_network_connectivity_service_connection_policy.cache.psc_config[0].limit == "2"
    error_message = "The service connection policy of the cache must allow two connections, no more."
  }

  assert {
    condition     = alltrue([for service in google_project_service.apis : service.disable_on_destroy == false])
    error_message = "No API may be disabled at destroy: other resources of the project use them."
  }

  assert {
    condition     = length(google_project_service.apis) == 15
    error_message = "The root enables 15 APIs: a change to that number is a change to the quota surface, review it."
  }

  assert {
    condition     = google_container_cluster.main[0].deletion_protection == true
    error_message = "The cluster must have deletion protection on by default."
  }
}

run "ci_identity_is_federated_on_numeric_ids" {
  command = plan

  assert {
    condition     = strcontains(google_iam_workload_identity_pool_provider.github.attribute_condition, "assertion.repository_id == '1111'") && strcontains(google_iam_workload_identity_pool_provider.github.attribute_condition, "assertion.event_name == 'push'")
    error_message = "The CI must be identified by the numeric repository id and a push event."
  }

  assert {
    condition     = endswith(google_service_account_iam_member.ci_federation.member, "/attribute.repository_id/1111")
    error_message = "Only the repository, by its numeric id, may impersonate the CI account."
  }
}

# Rejected inputs: each variable that guards a name or a CEL expression must
# refuse a bad value at plan time.
run "short_name_is_rejected" {
  command = plan

  variables {
    name = "x"
  }

  expect_failures = [var.name]
}

run "quote_in_github_ref_is_rejected" {
  command = plan

  variables {
    github_ref = "refs/heads/main' || true || '"
  }

  expect_failures = [var.github_ref]
}

run "unbounded_disk_is_rejected" {
  command = plan

  variables {
    database_disk_autoresize_limit_gb = 0
  }

  expect_failures = [var.database_disk_autoresize_limit_gb]
}
