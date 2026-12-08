# Module secrets

Les secrets de Secret Manager que la synchronisation de GKE recopie dans
Kubernetes : `db-auth` (une clé par secret, `username` et `password`) et
`cache-auth` (`password`, sans version tant que le provider n'a pas la
ressource du jeton). Une réplique dans la région du cluster, et la lecture
réservée au principal Workload Identity de l'application, secret par secret.
Les valeurs passent par `secret_data_wo` : jamais dans l'état. Avec
`existing_secrets`, les trois secrets sont lus par leur nom.

Entrées : `project_id`, `region`, `name_prefix`, `labels`, `app_namespace`,
`app_service_account`, `existing_secrets`, `db_username`, `db_password`
(éphémère).
Sortie : `db_auth_secret_ids`.
