# Couche GCP : tests de plan et projet existant

Ce fichier porte deux sections : ce que prouvent les tests de plan de `gcp/tofu/`, et le parcours d'un projet GCP qui contient déjà des objets. Le reste du guide de la couche est dans [le README du golden repo](../README.md).

Aucune commande de ce fichier n'est lancée par une tâche, un script ou la CI : `tofu plan`, `tofu apply` et `tofu import` contre un projet réel sont exécutés par la personne qui déploie, avec ses propres identifiants (constitution, principe X).

## Ce que les tests prouvent

`task gcp:test` joue `gcp/tofu/tests/*.tftest.hcl` (S40). Chaque `run` est un plan, et chaque provider est simulé par `mock_provider` : aucun identifiant n'est lu, aucun appel ne part. S40 refuse un `run` qui applique, un `run` sans `command` (le défaut est `apply`) et un bloc `provider` réel, puis vérifie que les assertions de `plan.tftest.hcl` échouent quand la valeur qu'elles gardent est retournée dans une copie de la racine.

Les tests prouvent la forme du code et du plan :

- Cloud SQL refuse le non chiffré (`ENCRYPTED_ONLY`), a une adresse privée seulement, utilise l'autorité de sa propre instance et garde ses deux protections contre la suppression ;
- le cache exige un jeton (`TOKEN_AUTH`) et TLS (`SERVER_AUTHENTICATION`) ;
- aucun secret n'arrive par un attribut en clair : les valeurs passent par `secret_data_wo` et `password_wo`, jamais stockés dans le state ;
- chaque secret a un réplica dans la région du cluster et une lecture donnée au principal Workload Identity de l'application seul ;
- le réseau est privé : nœuds privés, aucun point d'accès IP du plan de contrôle, accès privé aux API Google ;
- les bornes de coût tiennent : limite de croissance du disque, un shard sans réplica pour le cache, aucune API coupée à la destruction, quinze API activées ;
- le chemin « projet existant » (`existing.tftest.hcl`) : par défaut tout se crée, chaque entrée `existing_*` lit l'objet au lieu de le créer, et un cluster sans synchronisation des secrets ou hors flotte fait échouer le plan.

Ils ne prouvent pas que Google accepte ces valeurs, qu'une API activée est prête, que l'IAM s'est propagé, qu'un quota tient, ni que le nom d'un objet réutilisé existe. Un mock génère les attributs calculés et ne peut pas changer une valeur de configuration. Trois limites relevées avec OpenTofu 1.13.9, lues à l'exécution le 2026-12-01 :

- les identifiants que le provider valide par expression régulière reçoivent une valeur dans le test (réseau, compte de service) ;
- un bloc `import` actif fait planter `tofu test` sous `mock_provider` (« Importing is not supported in testing context »), donc `imports.tf.example` se vérifie par `tofu validate` et par la lecture de ses adresses, pas par un plan ;
- `override_data` ne peut pas changer un champ de configuration, seulement un champ calculé.

Le test réel de la synchronisation des secrets (ADR-007, condition 3) reste à faire sur un vrai projet.

## Projet existant

La racine crée tout par défaut. Quand le projet contient déjà un réseau, un cluster, une instance Cloud SQL ou les secrets de la pile, deux voies existent. Elles ne se mélangent pas pour un même objet.

| Voie | Quand | Effet |
| --- | --- | --- |
| Réutiliser sans gérer | l'objet garde son nom et son propriétaire, la racine s'en sert | une source `data` le lit, la racine ne le crée pas, ne le modifie pas et ne le détruit pas |
| Reprendre en gestion | l'objet porte le nom que la racine lui donnerait et doit désormais suivre le code | un bloc `import` le range dans le state, les plans suivants le font converger vers le code |

### Réutiliser sans gérer

Quatre entrées, vides par défaut. Aucune ne s'écrit dans un fichier `tfvars` du dépôt : on les passe en ligne de commande.

| Entrée | Réutilise | La racine crée encore, dedans |
| --- | --- | --- |
| `existing_network` | un réseau VPC du projet, par son nom | le sous-réseau, la plage et la connexion de services privés, la politique Private Service Connect du cache |
| `existing_cluster` | un cluster GKE régional de `var.region`, par son nom | l'installation de Config Sync sur son appartenance à la flotte ; ni le compte des nœuds ni son rôle |
| `existing_database_instance` | une instance Cloud SQL, par son nom | la base `app` et l'utilisateur `app` |
| `existing_secrets` | les trois secrets `<nom>-db-auth-username`, `<nom>-db-auth-password`, `<nom>-cache-auth-password` | l'accès en lecture de l'application, secret par secret, et la version que la racine écrit |

Exemple, pour un projet qui a déjà un réseau et un cluster (les valeurs obligatoires du guide du golden repo suivent, représentées par `...`) :

```text
tofu plan -out=tfplan -var 'existing_network=mon-reseau' -var 'existing_cluster=mon-cluster' ...
```

Ce que chaque objet réutilisé doit avoir, et que la racine ne gère pas :

- le cluster : la synchronisation des secrets activée et l'inscription dans une flotte. Le plan s'arrête avec une phrase si l'une manque (postconditions de `data.google_container_cluster.existing`, `cluster.tf`). Le reste de ce que la racine pose sur un cluster qu'elle crée (nœuds privés, endpoint DNS seul, Workload Identity, Gateway API) n'est pas vérifié pour le cluster réutilisé : c'est à son propriétaire de le contrôler, et les politiques de `gcp/policy/` lisent le code, pas l'objet réel ;
- l'instance : une adresse privée dans le réseau utilisé, TLS exigé et sa propre autorité de certification, ce que la racine pose sur celle qu'elle crée. Les sorties `database_private_ip` et `database_server_ca_cert` lisent l'instance réutilisée ;
- le réseau : des plages libres pour le sous-réseau (`10.0.0.0/20`, pods `10.16.0.0/14`, services `10.20.0.0/20`) et pour la connexion de services privés. Un chevauchement se voit à l'apply, par une erreur de Google. Si le réseau a déjà une connexion de services privés vers `servicenetworking.googleapis.com`, la racine veut la sienne : c'est un point non résolu, à traiter par un import de `google_service_networking_connection.private_services` (identifiant `<réseau>:servicenetworking.googleapis.com`, page du provider 8.12.0 lue le 2026-12-01) ou à signaler avant d'appliquer ;
- les secrets : la racine ajoute une version dans chaque secret réutilisé, et lit seulement leurs noms, jamais leurs versions (S15 refuse la source `google_secret_manager_secret_version`, qui mettrait une valeur en clair dans le state).

Le cas `existing-secret` du catalogue (`catalog/secrets.yaml`) est un autre sujet : c'est la conduite de la synchronisation de GKE face à un Secret Kubernetes de même nom (`db-auth`, `cache-auth`) déjà présent dans le cluster. La page de Google sur la synchronisation (lue le 2026-12-01 pour cette tâche) ne le dit pas, et le test de la condition 3 de l'ADR-007 ne l'a pas encore tranché. Sur un cluster réutilisé qui a déjà un Secret de ce nom, ne pas déployer avant ce test.

### Reprendre en gestion

Le fichier `gcp/tofu/imports.tf.example` contient un bloc `import` par objet que la racine sait créer : réseau, cluster, instance et sa base, secrets de `db-auth` et de `cache-auth`, API, fonction de flotte de Config Sync. Les identifiants viennent de la section « Import » de chaque page du provider `google` 8.12.0, lue le 2026-12-01.

1. Garder seulement les blocs des objets qui existent, sous les noms que donne la racine (`var.name`) : `cp gcp/tofu/imports.tf.example gcp/tofu/imports.tf`, puis supprimer les autres blocs.
2. `tofu plan -out=tfplan`, puis lire le plan comme ci-dessous.
3. `tofu apply tfplan` quand le plan ne détruit rien d'inattendu.
4. Supprimer `imports.tf` : un bloc `import` devient sans effet une fois l'objet dans le state, et S15 refuse un bloc actif dans la racine.

Aucun secret ne passe par un import : l'identifiant suffit, jamais la valeur. `-generate-config-out` ne sert pas ici : la racine écrit déjà chaque ressource, et OpenTofu ne génère pas de code quand le bloc `import` a un `for_each`, ce que font les secrets et les API (documentation OpenTofu 1.13.9, lue le 2026-12-01).

### Lire le plan avant d'appliquer

Un import n'écrit pas les réglages de l'objet dans le code. Le plan suivant compare l'objet réel au code de la racine et prévoit de changer l'objet pour qu'il lui ressemble, ou de le remplacer quand le réglage ne peut pas changer sur place. Un import vers une mauvaise adresse, ou vers un objet qui diffère trop, peut donc faire détruire l'objet. Cela se voit dans le plan, avant l'apply :

```text
tofu plan -out=tfplan
tofu show -json -plan=tfplan | jq -r '.resource_changes[] | select(.change.actions | index("delete")) | "\(.change.actions | join(",")) \(.address)"'
```

La seconde commande liste chaque ressource que le plan détruit ou remplace : `delete` pour une destruction, `delete,create` pour un remplacement. Les actions valides et la clé `resource_changes` sont décrites par le format JSON du plan d'OpenTofu 1.13.9 (lu le 2026-12-01). La liste doit être vide pour un import. Si elle nomme une ressource, ne pas appliquer : lire pourquoi (`action_reason` dans le JSON, ou le texte du plan, `tofu show -plan=tfplan`), corriger le code ou l'adresse, et recommencer.

Deux autres signes se lisent dans le même JSON : `change.importing` est présent pour chaque objet que le plan importe, et `previous_address` pour chaque ressource que le plan déplace d'une adresse à l'autre. Les blocs `moved` de la racine font passer un état écrit avant l'introduction des entrées `existing_*` vers les adresses `[0]` sans rien détruire : un plan qui détruit et recrée l'un des objets concernés au lieu de le déplacer révèle un état qui n'est pas celui que ces blocs attendent.

Le plan est chiffré par OpenTofu avec la clé Cloud KMS de `state_encryption_key` (ADR-008, condition 2) : seul qui peut utiliser cette clé peut le relire avec `tofu show`.
