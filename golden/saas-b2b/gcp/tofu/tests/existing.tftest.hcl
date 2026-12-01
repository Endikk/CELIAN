# Plan tests of the "existing project" path of the gcp root (spec 001, T166):
# the four inputs that reuse what a project already holds, and the default,
# which creates everything. Same rules as plan.tftest.hcl: every run is a
# plan, every provider is mocked, S40 checks both. A mock cannot show that
# the reused object exists or has the shape the root needs; the read of a
# real object stays a risk that gcp/README.md, "Projet existant", states.

mock_provider "google" {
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

  # What the root reads from a project that already holds these objects.
  mock_data "google_compute_network" {
    defaults = {
      id = "projects/celian-test-project/global/networks/shared-vpc"
    }
  }

  mock_data "google_sql_database_instance" {
    defaults = {
      private_ip_address = "10.1.2.3"
      server_ca_cert = [{
        cert             = "reused-certificate"
        common_name      = "mock"
        create_time      = "2026-01-01T00:00:00Z"
        expiration_time  = "2036-01-01T00:00:00Z"
        sha1_fingerprint = "mock"
      }]
    }
  }

  mock_data "google_container_cluster" {
    defaults = {
      fleet = [{
        project             = "celian-test-project"
        membership          = "projects/celian-test-project/locations/europe-west9/memberships/shared-cluster"
        pre_registered      = false
        membership_id       = "shared-cluster"
        membership_location = "europe-west9"
        membership_type     = "LIGHTWEIGHT"
      }]
      secret_sync_config = [{
        enabled         = true
        rotation_config = []
      }]
    }
  }
}

mock_provider "random" {}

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

run "default_creates_everything" {
  command = plan

  assert {
    condition = (
      length(google_compute_network.main) == 1
      && length(google_container_cluster.main) == 1
      && length(google_service_account.nodes) == 1
      && length(google_sql_database_instance.main) == 1
      && length(google_secret_manager_secret.db_auth) == 2
      && length(google_secret_manager_secret.cache_auth) == 1
    )
    error_message = "With no existing_* input, the root must create the network, the cluster, the instance and the secrets."
  }

  assert {
    condition = (
      length(data.google_compute_network.existing) == 0
      && length(data.google_container_cluster.existing) == 0
      && length(data.google_sql_database_instance.existing) == 0
      && length(data.google_secret_manager_secret.db_auth) == 0
      && length(data.google_secret_manager_secret.cache_auth) == 0
    )
    error_message = "With no existing_* input, the root must read nothing from the project."
  }
}

run "existing_network_is_read_not_created" {
  command = plan

  variables {
    existing_network = "shared-vpc"
  }

  assert {
    condition     = length(google_compute_network.main) == 0 && length(data.google_compute_network.existing) == 1
    error_message = "A reused network must be read, never created."
  }

  assert {
    condition     = google_compute_subnetwork.main.network == data.google_compute_network.existing[0].id
    error_message = "The subnet must be created in the reused network."
  }

  assert {
    condition     = google_sql_database_instance.main[0].settings[0].ip_configuration[0].private_network == data.google_compute_network.existing[0].id
    error_message = "Cloud SQL must sit on the reused network."
  }
}

run "existing_cluster_is_read_not_created" {
  command = plan

  variables {
    existing_cluster = "shared-cluster"
  }

  assert {
    condition     = length(google_container_cluster.main) == 0 && length(google_service_account.nodes) == 0 && length(google_project_iam_member.nodes) == 0 && length(data.google_container_cluster.existing) == 1
    error_message = "A reused cluster must be read, and its node account and role must not be created."
  }

  assert {
    condition     = google_gke_hub_feature_membership.configmanagement.membership == "shared-cluster"
    error_message = "Config Sync must be installed on the fleet membership of the reused cluster."
  }
}

run "existing_cluster_without_secret_sync_is_refused" {
  command = plan

  variables {
    existing_cluster = "shared-cluster"
  }

  override_data {
    target = data.google_container_cluster.existing[0]
    values = {
      secret_sync_config = []
    }
  }

  expect_failures = [data.google_container_cluster.existing]
}

run "existing_cluster_outside_a_fleet_is_refused" {
  command = plan

  variables {
    existing_cluster = "shared-cluster"
  }

  override_data {
    target = data.google_container_cluster.existing[0]
    values = {
      fleet = []
    }
  }

  expect_failures = [data.google_container_cluster.existing]
}

run "existing_database_instance_is_read_not_created" {
  command = plan

  variables {
    existing_database_instance = "shared-db"
  }

  assert {
    condition     = length(google_sql_database_instance.main) == 0 && length(data.google_sql_database_instance.existing) == 1
    error_message = "A reused instance must be read, never created."
  }

  assert {
    condition     = google_sql_database.app.instance == "shared-db" && google_sql_user.app.instance == "shared-db"
    error_message = "The database app and its user must be created on the reused instance."
  }

  assert {
    condition     = output.database_private_ip == "10.1.2.3" && nonsensitive(output.database_server_ca_cert) == "reused-certificate"
    error_message = "The outputs must read the host and the CA of the reused instance."
  }
}

run "existing_secrets_are_read_not_created" {
  command = plan

  variables {
    existing_secrets = true
  }

  assert {
    condition     = length(google_secret_manager_secret.db_auth) == 0 && length(google_secret_manager_secret.cache_auth) == 0
    error_message = "Reused secrets must be read, never created."
  }

  assert {
    condition     = length(data.google_secret_manager_secret.db_auth) == 2 && length(data.google_secret_manager_secret.cache_auth) == 1
    error_message = "The three secrets must be read by name."
  }

  assert {
    condition     = length(google_secret_manager_secret_iam_member.db_auth) == 2 && google_secret_manager_secret_iam_member.cache_auth.role == "roles/secretmanager.secretAccessor"
    error_message = "The read access of the application must still be granted secret by secret."
  }
}

run "bad_network_name_is_rejected" {
  command = plan

  variables {
    existing_network = "Not A Network"
  }

  expect_failures = [var.existing_network]
}

run "bad_cluster_name_is_rejected" {
  command = plan

  variables {
    existing_cluster = "projects/other/locations/x/clusters/y"
  }

  expect_failures = [var.existing_cluster]
}

run "bad_instance_name_is_rejected" {
  command = plan

  variables {
    existing_database_instance = "other-project:instance"
  }

  expect_failures = [var.existing_database_instance]
}
