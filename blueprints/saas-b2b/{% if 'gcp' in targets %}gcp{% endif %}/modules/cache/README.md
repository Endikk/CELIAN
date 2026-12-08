# Module cache

Memorystore for Valkey sans mode cluster, sans réplique, sur le plus petit
nœud, avec jeton et TLS dès la création et l'autorité de l'instance, joint par
Private Service Connect depuis le sous-réseau de GKE. Les valeurs qui font la
facture sont des littéraux, vérifiés par `gcp/policy/tofu_memorystore.rego`.

Entrées : `project_id`, `region`, `name_prefix`, `labels`, `network_id`,
`subnetwork_id`, `deletion_protection`.
Sorties : `cache_host`, `cache_port`, `cache_server_ca_certs`.
