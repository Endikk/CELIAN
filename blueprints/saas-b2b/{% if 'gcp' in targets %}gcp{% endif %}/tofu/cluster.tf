# GKE Autopilot cluster (ADR-008, decision), private nodes, control plane
# reached by its DNS endpoint only, Regular channel (ADR-004, version rule),
# registered in a fleet for Config Sync (ADR-010). Attributes: research RS-16.

# ADR-008, condition 4: a dedicated account for the nodes, never the default
# account of Compute Engine, which may hold more permissions than GKE needs.
# Existing project path (T166): with var.existing_cluster the cluster is read,
# not created, so the account of its nodes and the role of that account are not
# created either. count and the moved blocks keep the addresses of a state
# written before the count existed.
resource "google_service_account" "nodes" {
  count        = var.existing_cluster == null ? 1 : 0
  project      = var.project_id
  account_id   = "${var.name}-nodes"
  display_name = "GKE Autopilot nodes of ${var.name}"

  depends_on = [google_project_service.apis]
}

moved {
  from = google_service_account.nodes
  to   = google_service_account.nodes[0]
}

resource "google_project_iam_member" "nodes" {
  count   = var.existing_cluster == null ? 1 : 0
  project = var.project_id
  role    = "roles/container.defaultNodeServiceAccount"
  member  = "serviceAccount:${google_service_account.nodes[0].email}"
}

moved {
  from = google_project_iam_member.nodes
  to   = google_project_iam_member.nodes[0]
}

# The cluster that the stack reuses. The checks below stand for what the
# resource below sets and the manifests of gcp/k8s/ need: the plan stops, with
# a sentence, before an apply that would deploy onto a cluster that cannot
# serve them. They read the real cluster, so only a plan against the project
# shows them (gcp/README.md, "Projet existant").
data "google_container_cluster" "existing" {
  count    = var.existing_cluster == null ? 0 : 1
  project  = var.project_id
  name     = var.existing_cluster
  location = var.region

  lifecycle {
    postcondition {
      condition     = length(self.secret_sync_config) > 0 && try(self.secret_sync_config[0].enabled, false)
      error_message = "The cluster ${var.existing_cluster} has no secret sync: the Secrets of the application would never be created (ADR-007). Turn it on, or let the root create the cluster."
    }

    postcondition {
      condition     = length(self.fleet) > 0
      error_message = "The cluster ${var.existing_cluster} is in no fleet: Config Sync needs one (ADR-010). Register it, or let the root create the cluster."
    }
  }
}

locals {
  # The fleet membership of the cluster of the stack, created or read.
  cluster_fleet = one(concat(
    [for cluster in google_container_cluster.main : cluster.fleet[0]],
    [for cluster in data.google_container_cluster.existing : cluster.fleet[0]],
  ))
}

# Trivy finding justified (T109): AVD-GCP-0061 asks for master authorized
# networks, a list of CIDR ranges allowed on the IP endpoint of the control
# plane. That endpoint is disabled (ip_endpoints_config), so there is no IP
# access to restrict: the control plane answers on its DNS endpoint only,
# where IAM decides who connects (ADR-008, condition 5). Written by the platform engineer on
# 2026-11-25, reviewed for security on 2026-11-25. S15 accepts this one ignore
# comment only, by a closed list. The comment stays right above the resource,
# where Trivy reads it.
#trivy:ignore:AVD-GCP-0061
resource "google_container_cluster" "main" {
  count            = var.existing_cluster == null ? 1 : 0
  project          = var.project_id
  name             = var.name
  location         = var.region
  enable_autopilot = true

  # A minimum, not the running version: GKE upgrades the cluster within its
  # channel. A minor ("1.36") resolves to its highest valid patch. ADR-007,
  # condition 2, wants 1.35.5-gke.1163012 or later for the secret sync.
  min_master_version = local.platform.kubernetes_minor

  # ADR-008, condition 10: the documented teardown first lifts this
  # protection by an apply (var.deletion_protection, true by default, S15), then
  # destroys. The user runs both, never an agent.
  deletion_protection = var.deletion_protection

  network         = local.network_id
  subnetwork      = google_compute_subnetwork.main.id
  resource_labels = local.labels

  release_channel {
    channel = "REGULAR"
  }

  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }

  private_cluster_config {
    enable_private_nodes = true
  }

  # ADR-008, condition 5: written out, so that access to the control plane
  # depends on no implicit default. The DNS endpoint answers from any network
  # that reaches Google Cloud APIs, IAM deciding who connects; Google
  # recommends using it alone. External traffic is allowed so that the user
  # can apply the manifests of the layer from a workstation. Value proposed
  # by the platform engineer on 2026-11-25, to be confirmed in a security review.
  control_plane_endpoints_config {
    dns_endpoint_config {
      allow_external_traffic = true
      # Written false: no Kubernetes token or certificate authentication
      # through the DNS endpoint, IAM only. Argument names of the provider
      # page at v8.12.0, read on 2026-11-25; S15 (condition 5) refuses true
      # and an absent line.
      enable_k8s_tokens_via_dns = false
      enable_k8s_certs_via_dns  = false
    }

    ip_endpoints_config {
      enabled = false
    }
  }

  # ADR-008, condition 4: Autopilot creates the nodes under this account.
  cluster_autoscaling {
    auto_provisioning_defaults {
      service_account = google_service_account.nodes[0].email
    }
  }

  # ADR-005: the Gateway controller of GKE, standard channel of the CRDs. The
  # class of the Gateway is chosen with the manifests of step 14.
  gateway_api_config {
    channel = "CHANNEL_STANDARD"
  }

  # ADR-007: GKE syncs Secret Manager into Kubernetes Secrets. No rotation:
  # ADR-007, condition 2, would want an interval of 15 minutes at least for 3
  # secrets, and does not say whether a Secret follows a new version without
  # it (question left to the test of its condition 3).
  secret_sync_config {
    enabled = true
  }

  # ADR-010: Config Sync needs the cluster in a fleet (config_sync.tf).
  fleet {
    project = var.project_id
  }

  depends_on = [
    google_project_service.apis,
    google_project_iam_member.nodes,
  ]
}

moved {
  from = google_container_cluster.main
  to   = google_container_cluster.main[0]
}
