# Module gke

Le cluster GKE Autopilot : nœuds privés, plan de contrôle joint par son seul
point d'accès DNS, canal Regular, synchronisation des secrets, flotte pour
Config Sync, et un compte de service dédié aux nœuds. Avec `existing_cluster`,
le cluster est lu ; le plan s'arrête s'il n'a ni synchronisation des secrets
ni flotte.

Entrées : `project_id`, `region`, `name_prefix` (25 caractères au plus),
`labels`, `kubernetes_minor`, `network_id`, `subnetwork_id`,
`deletion_protection`, `existing_cluster`.
Sorties : `fleet_membership_id`, `fleet_membership_location`.
