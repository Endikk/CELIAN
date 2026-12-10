# Plan tests of the "existing project" path of the gcp layer (spec 001, T166):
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

run "default_creates_everything" {
  command = plan

  module {
    source = "../../modules/network"
  }

  assert {
    condition     = length(google_compute_network.main) == 1 && length(data.google_compute_network.existing) == 0
    error_message = "With no existing_network, the module must create the network and read nothing."
  }
}

run "default_creates_the_cluster" {
  command = plan

  module {
    source = "../../modules/gke"
  }

  assert {
    condition     = length(google_container_cluster.main) == 1 && length(google_service_account.nodes) == 1 && length(data.google_container_cluster.existing) == 0
    error_message = "With no existing_cluster, the module must create the cluster and its node account, and read nothing."
  }
}

run "default_creates_the_instance" {
  command = plan

  module {
    source = "../../modules/database"
  }

  assert {
    condition     = length(google_sql_database_instance.main) == 1 && length(data.google_sql_database_instance.existing) == 0
    error_message = "With no existing_database_instance, the module must create the instance and read nothing."
  }
}

run "default_creates_the_secrets" {
  command = plan

  module {
    source = "../../modules/secrets"
  }

  assert {
    condition = (
      length(google_secret_manager_secret.db_auth) == 2
      && length(google_secret_manager_secret.cache_auth) == 1
      && length(data.google_secret_manager_secret.db_auth) == 0
      && length(data.google_secret_manager_secret.cache_auth) == 0
    )
    error_message = "With no existing_secrets, the module must create the three secrets and read none."
  }
}

run "existing_network_is_read_not_created" {
  command = plan

  module {
    source = "../../modules/network"
  }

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
    condition     = output.network_id == data.google_compute_network.existing[0].id
    error_message = "The network that the other modules receive, Cloud SQL included, must be the reused one."
  }
}

run "existing_cluster_is_read_not_created" {
  command = plan

  module {
    source = "../../modules/gke"
  }

  variables {
    existing_cluster = "shared-cluster"
  }

  assert {
    condition     = length(google_container_cluster.main) == 0 && length(google_service_account.nodes) == 0 && length(google_project_iam_member.nodes) == 0 && length(data.google_container_cluster.existing) == 1
    error_message = "A reused cluster must be read, and its node account and role must not be created."
  }

  assert {
    condition     = output.fleet_membership_id == "shared-cluster"
    error_message = "Config Sync must be installed on the fleet membership of the reused cluster."
  }
}

run "existing_cluster_without_secret_sync_is_refused" {
  command = plan

  module {
    source = "../../modules/gke"
  }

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

  module {
    source = "../../modules/gke"
  }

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

  module {
    source = "../../modules/database"
  }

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

  module {
    source = "../../modules/secrets"
  }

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
