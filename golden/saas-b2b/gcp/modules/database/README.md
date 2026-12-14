# Module database

Cloud SQL pour PostgreSQL, en IP privée seule, TLS imposé avec l'autorité de
l'instance, sauvegardes quotidiennes, disque borné, double protection contre
la suppression. Crée la base `app` et son utilisateur, dont le mot de passe
passe par `password_wo` : il n'entre ni dans l'état ni dans un plan. Avec
`existing_database_instance`, l'instance est lue et la base et l'utilisateur
sont créés dessus.

La disponibilité suit la charge du projet : `availability_type` vaut `ZONAL`
pour `small` et `medium`, `REGIONAL` pour `large`, qui double le prix de
l'instance et refuse les tiers shared-core, hors SLA (README de `gcp/`, « La
charge attendue »).

Entrées : `project_id`, `region`, `name_prefix`, `labels`, `network_id`,
`database_tier`, `availability_type`, `database_disk_autoresize_limit_gb`,
`database_retained_backups`, `deletion_protection`,
`existing_database_instance`, `db_password` (éphémère).
Sorties : `database_private_ip`, `database_server_ca_cert` (sensible),
`availability_type` (nulle pour une instance réutilisée, lue par les tests de
la racine), `user_name`.
