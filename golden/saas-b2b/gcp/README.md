# Couche GCP : lancer le projet sur votre propre projet Google Cloud

Ce dossier décrit la cible GCP du projet. CELIAN ne la déploie pas : ni la CI ni un agent ne lancent d'apply. Vous la déployez vous-même, depuis votre terminal, sur votre projet et votre facture. Ce guide donne l'ordre, les commandes, ce qui reste manuel et ce que ce dépôt n'a pas pu prouver sans vrai apply.

Toutes les commandes `tofu apply` de ce guide créent des ressources payantes. Fixez le budget avant, avec la racine `gcp/budget/` ([son README](budget/README.md)), et lisez chaque plan avant de le valider.

## Les trois racines et leur ordre

| Ordre | Dossier | Rôle | Qui le lance |
| --- | --- | --- | --- |
| 1 | `bootstrap/` | API de base, bucket de l'état, clé Cloud KMS, identité de la CI | vous, une fois, avec vos droits |
| 2 | `budget/` | alerte budget du projet | vous, avec un rôle sur le compte de facturation |
| 3 | `envs/prod/` | réseau, GKE Autopilot, Cloud SQL, Memorystore, Secret Manager, Config Sync, par les modules de `modules/` | vous |

La racine `bootstrap/` passe en premier parce que les deux autres lisent son bucket et sa clé dès leur `tofu init`. Aucune des deux ne peut les créer : un état a besoin de son bucket avant le premier init.

L'état de `bootstrap/` reste en local, dans `terraform.tfstate` à côté de ses fichiers. Git l'ignore. Il ne contient aucun secret : la racine n'a ni valeur éphémère ni attribut en écriture seule, seulement des noms, des identifiants et des droits. Gardez ce fichier. Sans lui, OpenTofu ne sait plus que le bucket, la clé et le compte lui appartiennent, et il faut les réimporter un par un.

## Règles de gestion

Le code OpenTofu de la couche suit quatre règles. S15 les vérifie à chaque `task check` (`gcp/policy/tofu_conventions.rego`, `tofu_finops.rego` et `tofu_teardown.rego`) : un écart fait échouer la CI.

```text
gcp/
  bootstrap/     racine d'amorçage : bucket de l'état, clé KMS, identité de la CI
  budget/        racine de l'alerte budget
  envs/
    prod/        racine de l'environnement : appels des modules, état, provider
                 main.tf, backend.tf, providers.tf, variables.tf, outputs.tf,
                 moved.tf, apis.tf, quota.tf, imports.tf.example,
                 terraform.tfvars.example, tests/
  modules/       une brique par dossier : main.tf, variables.tf, outputs.tf,
                 versions.tf, README.md
    network/  gke/  database/  cache/  secrets/  registry/  config-sync/
  policy/        politiques conftest et leurs cas d'échec
```

**Nommage.** Chaque ressource s'appelle `<projet>-<env>-<brique>`, par exemple `saas-b2b-prod-database`. La racine calcule le préfixe `<projet>-<env>` une seule fois, dans `local.name_prefix`, et le passe aux modules. L'environnement est celui du dossier (`env = "prod"` dans les `locals` de `envs/prod/main.tf`) et tient en 2 à 4 caractères : un identifiant de compte de service fait 30 caractères au plus, et `<projet>-<env>-gke` doit y entrer avec un nom de projet de 20. Deux sortes de noms restent hors de la règle : ceux que Google impose, comme la fonction de flotte `configmanagement`, et ceux qui vivent dans un parent déjà nommé, comme la base `app` de l'instance.

**Labels.** Toute ressource qui accepte des labels porte `app`, `env`, `managed-by = "opentofu"` et `component`, plus `owner` et `ttl`, que vous donnez (R-05). La racine construit `local.labels` et le passe au provider par `default_labels`, qui l'applique aux ressources dont le champ `labels` est au premier niveau (guide « Provider reference » du provider google v8.12.0, lu le 2026-12-08 : <https://github.com/hashicorp/terraform-provider-google/blob/v8.12.0/website/docs/guides/provider_reference.html.markdown>). Chaque module ajoute `component` et écrit ses labels sur chaque ressource, parce que deux d'entre elles les rangent ailleurs : `resource_labels` pour le cluster, `settings.user_labels` pour Cloud SQL.

**Variables.** Chaque variable est typée et décrite. Celles qui viennent de vous portent une `validation` dans la racine, et les modules `network`, `gke`, `database` et `secrets` valident aussi les leurs.

**Modules.** Un module ne contient aucune valeur propre au projet : ni nom, ni région, ni identifiant de projet. Il reçoit tout de la racine. Les versions des providers sont figées une seule fois, dans `envs/prod/providers.tf` et son `.terraform.lock.hcl` ; un module ne nomme que la source. Un fichier seul et trivial reste dans la racine (`apis.tf`, `quota.tf`).

### Ajouter un environnement

Le dépôt n'en génère qu'un, `envs/prod/`. Pour une préproduction :

1. Copiez le dossier : `cp -R gcp/envs/prod gcp/envs/stg`, puis supprimez de la copie `moved.tf` et `imports.tf.example`, qui ne servent qu'à l'état de `prod`.
2. Dans `envs/stg/main.tf`, écrivez `env = "stg"` : 2 à 4 caractères, d'où `stg` plutôt que `staging`.
3. Dans `envs/stg/backend.tf`, donnez à l'état un préfixe à lui, par exemple `prefix = "stg"`, pour que les deux états ne se mêlent jamais.
4. Prenez un projet GCP par environnement. Copiez aussi `bootstrap/`, dont l'état reste en local dans son dossier, et `budget/`, puis lancez-les sur ce projet avec `TF_VAR_env=stg`.
5. Les manifestes de `gcp/k8s/` nomment les secrets de `prod` : l'environnement a besoin de ses propres valeurs. Le workflow `gcp-plan.yml` et les contrôles S14, S15 et S40 (`gcp/tests/static/`) ne lisent que `envs/prod/` : ajoutez-y le nouveau dossier.

## La charge attendue : ce que chaque choix change

L'entretien pose une question, « charge attendue », quand la cible GCP est choisie. Sa réponse est le champ `load` de `celian.spec.yaml`, et `load` de `envs/prod/` doit lui être égal (l'exemple de `TOFU_VARS` plus bas l'écrit). Elle ne change rien sur la cible locale : un seul réplica en local, quoi que vous répondiez.

| Choix | Cloud SQL | API et front | PodDisruptionBudget | Répartition entre zones |
| --- | --- | --- | --- | --- |
| `small` : moins de 50 utilisateurs, une équipe | `ZONAL`, tier libre | 1 réplica chacun | non | non |
| `medium` : de 50 à 250 utilisateurs | `ZONAL`, tier libre | 2 réplicas chacun | oui, `minAvailable: 1` par déploiement | oui, `topologySpreadConstraints` sur `topology.kubernetes.io/zone` |
| `large` : plus de 250 utilisateurs, ou service critique | `REGIONAL` (haute disponibilité), tiers shared-core refusés | 2 réplicas chacun | oui | oui |

Les réplicas, les budgets et la répartition sont dans `k8s/overlays/prod/` (`kustomization.yaml` et `pdb.yaml`), que Config Sync applique par `gcp/k8s/prod/`. La disponibilité de Cloud SQL est dans `modules/database/`, déduite de `load` par `envs/prod/main.tf`. Si vous changez la charge en cours de route, changez le champ de la spec, les manifestes et la valeur de `load` ensemble : ils ne se lisent pas l'un l'autre.

**Le coût.** La haute disponibilité de `large` double le prix de l'instance. Google : « An HA-configured instance costs twice as much as a standalone instance. » Le dépôt n'a pas d'estimation de coût exploitable (voir `budget/README.md`) : lisez le plan et le budget avant d'appliquer un `large`.

**La disponibilité.** Même page : « In the event of an instance or zone failure, the standby instance becomes the new primary instance. » (<https://docs.cloud.google.com/sql/docs/postgres/high-availability>, lue le 2026-12-09). Le SLA de Cloud SQL ne couvre pas tout : « Shared-core Instances and single-zone Instances are excluded from the Covered Service. » (<https://cloud.google.com/sql/sla>, lue le 2026-12-09). Une instance `ZONAL` est donc hors SLA, et `large` refuse `db-f1-micro` et `db-g1-small`, que la même phrase exclut : la haute disponibilité y serait payée sans la garantie. La page de la haute disponibilité ne dit pas si un tier shared-core accepte `REGIONAL` ; le refus ne dépend pas de cette réponse. Le pourcentage de disponibilité du SLA n'a pas été relu ici : lisez-le à la source avant de vous engager sur un chiffre.

**Les budgets d'interruption.** Un seul des deux champs est permis : « You can specify only one of maxUnavailable and minAvailable in a single PodDisruptionBudget. » (<https://kubernetes.io/docs/tasks/run-application/configure-pdb/>, `apiVersion: policy/v1`, lue le 2026-12-09). Le blueprint écrit `minAvailable: 1`, ce qui demande deux réplicas pour qu'un nœud puisse être vidé.

**La répartition.** GKE recommande `topologySpreadConstraints` pour répartir les pods entre zones (<https://docs.cloud.google.com/kubernetes-engine/docs/how-to/gke-zonal-topology>, lue le 2026-12-09). Le blueprint écrit `maxSkew: 1` et `whenUnsatisfiable: ScheduleAnyway` : un pod qui ne peut pas respecter la répartition est tout de même planifié, l'écart est seulement réduit (<https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/>, lue le 2026-12-09).

**Avec un projet existant.** Si `existing_database_instance` est donné, l'instance est lue et non créée : sa disponibilité et son tier sont ceux de son propriétaire, et la vérification des tiers de `large` ne s'applique pas.

## Projet neuf, pas à pas

### 1. Le projet et la facturation (manuel)

Créez le projet, dans la console ou avec `gcloud projects create <celian-golden-example>`. L'identifiant fait de 6 à 30 caractères, en minuscules, chiffres et tirets, commence par une lettre et ne finit pas par un tiret. Il ne change plus après la création. Source : <https://docs.cloud.google.com/resource-manager/docs/creating-managing-projects>, lue le 2026-12-01.

Liez ensuite un compte de facturation au projet, dans la console : la page de Google ne donne pour cela que le chemin de la console, et un projet sans compte de facturation actif n'utilise aucun service (<https://docs.cloud.google.com/billing/docs/how-to/modify-project>, lue le 2026-12-01). Ce dépôt ne le fait pas pour vous.

Le compte qui lance `bootstrap/` doit pouvoir créer des API, un bucket, un anneau de clés, un pool de fédération, un compte de service et des droits sur le projet. La liste minimale de rôles n'est pas établie ici : aucune page lue ne la donne. Sur un projet neuf que vous administrez, prenez un compte qui l'administre, puis resserrez en lisant les refus d'un `tofu plan`. Google décrit `roles/resourcemanager.projectIamAdmin` comme le rôle qui administre les politiques d'accès d'un projet (<https://docs.cloud.google.com/iam/docs/roles-permissions/resourcemanager>, lue le 2026-12-01), ce que la racine fait en écrivant les droits du compte de plan.

### 2. Vos identifiants locaux

```bash
gcloud auth application-default login
```

Commande de la page <https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment>, lue le 2026-12-01. Cette page dit que ces identifiants peuvent ne pas suffire pour certaines API sans réglage de plus : si un plan répond 403 sur un projet de quota, la racine `budget/` montre le réglage du provider (`billing_project` et `user_project_override`), qu'il faudrait reprendre ici. C'est un point non prouvé.

### 3. Les identifiants numériques du dépôt (manuel)

La fédération de la CI se fonde sur l'identifiant numérique du dépôt et de son propriétaire, jamais sur leur nom, qu'un tiers peut reprendre après un renommage. Lisez-les une fois :

```bash
gh api repos/celian-owners/saas-b2b --jq '.id, .owner.id'
```

La commande affiche deux nombres, l'identifiant du dépôt puis celui du propriétaire. La forme de la réponse est celle de l'API de GitHub, lue le 2026-12-01 sur un dépôt public.

### 4. Amorcer

```bash
cd gcp/bootstrap
export TF_VAR_project_id=<celian-golden-example>
export TF_VAR_region=europe-west9
export TF_VAR_name=saas-b2b
export TF_VAR_github_repository_id=<ID DU DEPOT>
export TF_VAR_github_repository_owner_id=<ID DU PROPRIETAIRE>
export TF_VAR_github_environment=gcp-plan
tofu init -lockfile=readonly
tofu plan
```

`saas-b2b` est le nom court du projet, le même que dans `envs/prod/`. `europe-west9` est la région de la pile : le bucket et l'anneau de clés y sont créés. Lisez le plan : il doit ajouter les API, le bucket, l'anneau et la clé, le pool, le fournisseur et le compte de plan, leurs droits, et ne rien détruire. Quand il est conforme, vous lancez l'apply vous-même :

```bash
tofu apply
tofu output
```

Les quatre sorties sont celles dont la suite a besoin : `state_bucket`, `state_encryption_key`, `workload_identity_provider`, `plan_service_account`. Aucune n'est un secret.

Si l'apply échoue sur une API ou sur un droit juste après leur création, relancez-le. L'ordre d'activation des API et le délai de propagation des droits ne sont pas prouvés (voir la dernière section).

### 5. L'environnement GitHub et les variables de la CI (manuel)

**Sur un dépôt privé en GitHub Free, les environnements ne se configurent pas : n'activez pas `gcp-plan.yml`.** La page citée plus bas dit que les comptes Free ne configurent d'environnements que pour des dépôts publics. Elle dit aussi qu'un workflow qui nomme un environnement absent le crée, et que cet environnement n'a alors aucune règle de protection. Sans relecteur requis, le job tourne donc sans approbation, et la fédération ne s'y oppose pas : elle vérifie le nom de l'environnement dans le jeton, pas ses règles. À la place : supprimez `.github/workflows/gcp-plan.yml` du dépôt, sautez cette étape 5, et lancez le plan depuis votre terminal avec vos droits (`tofu plan -var-file=plan.tfvars`, étape 6) avant chaque fusion d'une PR qui touche `gcp/envs/prod/` ou `gcp/modules/`. Ou passez le dépôt en public, ou choisissez une offre GitHub qui permet les environnements sur un dépôt privé : la page lue ne nomme pas les offres, vérifiez la vôtre. Le reste du guide ne change pas.

Le workflow `gcp-plan.yml` lance un `tofu plan` sur chaque PR qui touche `gcp/envs/prod/` ou `gcp/modules/`. Un plan lit l'état, qui contient des secrets : un relecteur doit donc approuver chaque exécution après avoir lu le diff de la PR. Le job reste inerte (ignoré, aucun relecteur sollicité) tant que la variable `GCP_PLAN_SERVICE_ACCOUNT` est vide : vous la renseignez en dernier, après la vérification du point 3.

1. Dans GitHub : Settings, Environments, New environment, puis le nom `gcp-plan` (la valeur de `TF_VAR_github_environment` ci-dessus).
2. Cochez Required reviewers et nommez au plus 6 personnes ou équipes ; une seule suffit à approuver. Cochez Prevent self-review si l'auteur d'une PR ne doit pas approuver son propre plan.
3. Vérifiez que la protection existe, avant de renseigner `GCP_PLAN_SERVICE_ACCOUNT` : `gh api repos/<propriétaire>/<dépôt>/environments/gcp-plan --jq '.protection_rules'` doit montrer une règle de type `required_reviewers` dont la liste `reviewers` n'est pas vide (route « Get an environment », <https://docs.github.com/en/rest/deployments/environments>, lue le 2026-12-01). Un 404, une liste vide ou une règle sans relecteur veut dire que le plan tournerait sans approbation : ne renseignez pas la variable.

Source : <https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments>, lue le 2026-12-01. La même page dit que les comptes GitHub Free ne configurent d'environnements que pour des dépôts publics : sur un dépôt privé en offre gratuite, cette protection n'existe pas, et le workflow ne doit pas être activé tel quel.

Puis les variables du dépôt, depuis les sorties de l'étape 4 :

```bash
gh variable set TOFU_STATE_BUCKET --body "<state_bucket>"
gh variable set GCP_WORKLOAD_IDENTITY_PROVIDER --body "<workload_identity_provider>"
gh variable set TOFU_VARS < plan.tfvars
# En dernier, après la vérification du point 3 : tant qu'elle est vide, gcp-plan.yml ne démarre pas.
gh variable set GCP_PLAN_SERVICE_ACCOUNT --body "<plan_service_account>"
```

Syntaxe de `gh variable set` : <https://cli.github.com/manual/gh_variable_set>, lue le 2026-12-01. Ce sont des variables, pas des secrets : le workflow n'utilise aucun secret, et GitHub montre leur valeur à qui lit le dépôt. `TOFU_VARS` est le texte du fichier de variables de `envs/prod/`. Un exemple, sans valeur réelle :

```hcl
project_id                        = "<celian-golden-example>"
region                            = "europe-west9"
name                              = "saas-b2b"
state_encryption_key              = "<state_encryption_key>"
load                              = "small"
database_tier                     = "<tier validé avec l'équipe du projet>"
database_disk_autoresize_limit_gb = <limite en Go>
database_retained_backups         = <nombre>
owner                             = "<propriétaire>"
ttl                               = "<date AAAA-MM-JJ>"
app_namespace                     = "<namespace>"
app_service_account               = "<compte de service Kubernetes>"
```

N'y mettez pas `deletion_protection` : la valeur par défaut, vraie, reste celle du plan. Aucune taille n'est conseillée ici, parce que le dépôt n'a pas d'estimation de coût exploitable (voir `budget/README.md`).

### 6. Le budget, puis la racine principale

Appliquez la racine `budget/` en suivant [son README](budget/README.md), avant la racine principale. Puis, pour `envs/prod/` :

```bash
cd ../envs/prod
tofu init -lockfile=readonly -backend-config="bucket=<state_bucket>"
```

Seul `bucket` passe par `-backend-config`. Ne passez jamais `prefix` : il est écrit dans `backend.tf` (valeur `main`), et une valeur de la ligne de commande l'écraserait sans trace. Après l'init, relisez `.terraform/terraform.tfstate` et vérifiez `prefix = "main"`.

Écrivez ensuite vos valeurs dans un fichier `plan.tfvars` de votre poste, hors du dépôt (le même contenu que `TOFU_VARS`), puis :

```bash
tofu plan -var-file=plan.tfvars
```

L'apply de cette racine est votre choix, sur votre terminal : lisez le plan en entier, puis lancez `tofu apply -var-file=plan.tfvars` quand vous l'acceptez. Le démontage à deux temps est décrit dans [la page du blueprint](../docs/blueprint.md#démontage-en-deux-temps). Après l'apply, les valeurs que seul l'apply produit (hôte et autorité de Cloud SQL et de Memorystore) se recopient dans `k8s/values/`, dans une PR relue, comme le dit cette même page.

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
| `existing_secrets` | les trois secrets `<nom>-prod-db-auth-username`, `<nom>-prod-db-auth-password`, `<nom>-prod-cache-auth-password` | l'accès en lecture de l'application, secret par secret, et la version que la racine écrit |

Exemple, pour un projet qui a déjà un réseau et un cluster (les valeurs obligatoires du guide du golden repo suivent, représentées par `...`) :

```text
tofu plan -out=tfplan -var 'existing_network=mon-reseau' -var 'existing_cluster=mon-cluster' ...
```

Ce que chaque objet réutilisé doit avoir, et que la racine ne gère pas :

- le cluster : la synchronisation des secrets activée et l'inscription dans une flotte. Le plan s'arrête avec une phrase si l'une manque (postconditions de `data.google_container_cluster.existing`, `modules/gke/main.tf`), ou l'apply au premier passage (voir « Le premier plan » plus bas). Le reste de ce que la racine pose sur un cluster qu'elle crée (nœuds privés, endpoint DNS seul, Workload Identity, Gateway API) n'est pas vérifié pour le cluster réutilisé : c'est à son propriétaire de le contrôler, et les politiques de `gcp/policy/` lisent le code, pas l'objet réel ;
- l'instance : une adresse privée dans le réseau utilisé, TLS exigé et sa propre autorité de certification, ce que la racine pose sur celle qu'elle crée. Les sorties `database_private_ip` et `database_server_ca_cert` lisent l'instance réutilisée ;
- le réseau : des plages libres pour le sous-réseau (`10.0.0.0/20`, pods `10.16.0.0/14`, services `10.20.0.0/20`) et pour la connexion de services privés. Un chevauchement se voit à l'apply, par une erreur de Google. Si le réseau a déjà une connexion de services privés vers `servicenetworking.googleapis.com`, la racine veut la sienne : c'est un point non résolu, à traiter par un import de `module.network.google_service_networking_connection.private_services` (identifiant `<réseau>:servicenetworking.googleapis.com`, page du provider 8.12.0 lue le 2026-12-01) ou à signaler avant d'appliquer ;
- les secrets : la racine ajoute une version dans chaque secret réutilisé, et lit seulement leurs noms, jamais leurs versions (S15 refuse la source `google_secret_manager_secret_version`, qui mettrait une valeur en clair dans le state).

**Le premier plan.** Les modules `network`, `gke` et `secrets` attendent les API de `envs/prod/apis.tf` (`depends_on` dans `envs/prod/main.tf`), pour qu'aucun objet ne soit créé avant que son API soit active. Tant que ces API restent à activer, donc au premier plan d'un projet où la racine n'a jamais été appliquée, OpenTofu lit leurs sources pendant l'apply et non pendant le plan. Le plan l'écrit pour chaque source `existing_*` de ces trois modules, et pour `data.google_project.main` du module `secrets` :

```text
# module.gke.data.google_container_cluster.existing[0] will be read during apply
# (depends on a resource or a module with changes pending)
```

Les valeurs qui en viennent sont `(known after apply)`. Ce que cela change : les postconditions du cluster réutilisé ne jouent qu'à l'apply. Un cluster sans synchronisation des secrets ou hors flotte arrête l'apply, et non le plan, une fois créés les objets qui n'en dépendent pas, Cloud SQL et Memorystore compris. Un nom d'objet réutilisé qui n'existe pas se découvre de même à l'apply. L'instance Cloud SQL réutilisée est lue au plan : le module `database` n'attend pas les API. Constat fait avec OpenTofu 1.13.9 et des providers simulés le 2026-12-14 ; la page `depends_on` d'OpenTofu prévient qu'une dépendance de module rend plus de valeurs inconnues au plan (<https://opentofu.org/docs/language/meta-arguments/depends_on/>, lue le 2026-12-14).

Pour garder ces contrôles au plan quand vous passez une entrée `existing_*`, activez d'abord les API seules, puis planifiez le reste :

```text
tofu plan -out=tfplan-apis -target=google_project_service.apis ...
tofu apply tfplan-apis
tofu plan -out=tfplan -var 'existing_network=mon-reseau' -var 'existing_cluster=mon-cluster' ...
```

Le premier plan ne contient que les seize `google_project_service` de `apis.tf` : relisez-le avant de l'appliquer. OpenTofu réserve `-target` aux circonstances exceptionnelles, dont le contournement d'une limite d'OpenTofu (page `tofu plan`, <https://opentofu.org/docs/cli/commands/plan/>, lue le 2026-12-14) ; c'en est une, et elle ne sert qu'une fois. Les plans suivants lisent tout au plan.

Le cas `existing-secret` du catalogue de CELIAN (brique `secrets`) est un autre sujet : c'est la conduite de la synchronisation de GKE face à un Secret Kubernetes de même nom (`db-auth`, `cache-auth`) déjà présent dans le cluster. La page de Google sur la synchronisation (lue le 2026-12-01 pour cette tâche) ne le dit pas, et le test de la condition 3 de l'ADR-007 ne l'a pas encore tranché. Sur un cluster réutilisé qui a déjà un Secret de ce nom, ne pas déployer avant ce test.

### Reprendre en gestion

Le fichier `gcp/envs/prod/imports.tf.example` contient un bloc `import` par objet que la racine sait créer : réseau, cluster, instance et sa base, secrets de `db-auth` et de `cache-auth`, API, fonction de flotte de Config Sync. Les identifiants viennent de la section « Import » de chaque page du provider `google` 8.12.0, lue le 2026-12-01.

1. Garder seulement les blocs des objets qui existent, sous les noms que donne la racine (`local.name_prefix`, soit `<nom>-prod`) : `cp gcp/envs/prod/imports.tf.example gcp/envs/prod/imports.tf`, puis supprimer les autres blocs.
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

Deux autres signes se lisent dans le même JSON : `change.importing` est présent pour chaque objet que le plan importe, et `previous_address` pour chaque ressource que le plan déplace d'une adresse à l'autre. Les blocs `moved` de `envs/prod/moved.tf` font passer un état écrit par l'ancienne racine `gcp/tofu/` vers les adresses des modules, y compris un état d'avant les entrées `existing_*` : un plan qui détruit et recrée l'un des objets concernés au lieu de le déplacer révèle un état qui n'est pas celui que ces blocs attendent, ou un nom qui a changé (voir « Migrer un état de `gcp/tofu` »).

Le plan est chiffré par OpenTofu avec la clé Cloud KMS de `state_encryption_key` (ADR-008, condition 2) : seul qui peut utiliser cette clé peut le relire avec `tofu show`.

### Migrer un état de `gcp/tofu`

Les versions précédentes de ce dépôt rangeaient tout dans une seule racine, `gcp/tofu/`. Un état appliqué depuis cette racine se reprend depuis `envs/prod/`, avec le même préfixe d'état (`main`) : un bloc `moved` par ressource, dans `envs/prod/moved.tf`, déplace chaque adresse vers son module sans rien détruire.

Les noms, eux, changent. Le réseau, le cluster et l'instance Cloud SQL s'appelaient `saas-b2b` ; ils s'appellent `saas-b2b-prod-network`, `saas-b2b-prod-gke` et `saas-b2b-prod-database`, et chaque autre objet reçoit de même `-prod-` et le nom de sa brique. Un bloc `moved` ne couvre pas un nom. Chaque objet que Google ne sait pas renommer apparaît dans le plan comme un remplacement (`delete,create`), et la commande de la section précédente les liste. La protection contre la suppression arrête ceux du cluster, de Cloud SQL et de Memorystore. Rien n'arrête les autres : un secret remplacé perd ses versions, un dépôt d'images ses images. N'appliquez pas ce plan. Décidez objet par objet avec le relecteur du projet.

La racine `bootstrap/` renomme de même son bucket, son anneau et sa clé, que `prevent_destroy` protège : son plan échoue. Sur un projet déjà amorcé, ne la relancez pas, et passez l'ancien bucket à `tofu init` dans `envs/prod/`.

## Ce que les tests prouvent

`task gcp:test` joue `gcp/envs/prod/tests/*.tftest.hcl` (S40). Chaque `run` est un plan, et chaque provider est simulé par `mock_provider` : aucun identifiant n'est lu, aucun appel ne part. S40 refuse un `run` qui applique, un `run` sans `command` (le défaut est `apply`) et un bloc `provider` réel, puis vérifie que les assertions de `plan.tftest.hcl` échouent quand la valeur qu'elles gardent est retournée dans une copie de la racine et de ses modules.

Les tests prouvent la forme du code et du plan :

- Cloud SQL refuse le non chiffré (`ENCRYPTED_ONLY`), a une adresse privée seulement, utilise l'autorité de sa propre instance et garde ses deux protections contre la suppression ;
- le cache exige un jeton (`TOKEN_AUTH`) et TLS (`SERVER_AUTHENTICATION`) ;
- aucun secret n'arrive par un attribut en clair : les valeurs passent par `secret_data_wo` et `password_wo`, jamais stockés dans le state ;
- chaque secret a un réplica dans la région du cluster et une lecture donnée au principal Workload Identity de l'application seul ;
- le réseau est privé : nœuds privés, aucun point d'accès IP du plan de contrôle, accès privé aux API Google ;
- les bornes de coût tiennent : limite de croissance du disque, un shard sans réplica pour le cache, aucune API coupée à la destruction, seize API activées ;
- la racine déduit la disponibilité de Cloud SQL de `load` : `ZONAL` pour `small`, `REGIONAL` pour `large`. Deux `run` planifient la racine elle-même et lisent la sortie `availability_type` du module `database` ;
- le chemin « projet existant » (`existing.tftest.hcl`) : par défaut tout se crée, chaque entrée `existing_*` lit l'objet au lieu de le créer, et un cluster sans synchronisation des secrets ou hors flotte fait échouer le plan du module (à la racine, au premier plan, voir « Le premier plan »).

Ils ne prouvent pas que Google accepte ces valeurs, qu'une API activée est prête, que l'IAM s'est propagé, qu'un quota tient, ni que le nom d'un objet réutilisé existe. Un mock génère les attributs calculés et ne peut pas changer une valeur de configuration. Trois limites relevées avec OpenTofu 1.13.9, lues à l'exécution le 2026-12-01 :

- les identifiants que le provider valide par expression régulière reçoivent une valeur dans le test (réseau, compte de service) ;
- un bloc `import` actif fait planter `tofu test` sous `mock_provider` (« Importing is not supported in testing context »), donc `imports.tf.example` se vérifie par `tofu validate` et par la lecture de ses adresses, pas par un plan ;
- `override_data` ne peut pas changer un champ de configuration, seulement un champ calculé.

Le test réel de la synchronisation des secrets (ADR-007, condition 3) reste à faire sur un vrai projet.

## La CI : un plan sur PR, jamais d'apply

`gcp-plan.yml` lance `tofu init` puis `tofu plan -lock=false` sur une PR, sous l'identité du compte `saas-b2b-prod-plan` obtenue par la fédération : GitHub remet au job un jeton OIDC de courte durée, le fournisseur de `bootstrap/` l'échange, et aucune clé de compte de service n'existe nulle part. Le fournisseur n'accepte que :

- le dépôt et son propriétaire, par leur identifiant numérique ;
- l'événement `pull_request` : un push, une exécution planifiée ou manuelle n'obtient rien ;
- l'environnement `gcp-plan`, donc un job que ses relecteurs ont approuvé.

Le compte de plan ne lit que : des rôles de lecture par service, la lecture du bucket de l'état, et le chiffrement et le déchiffrement avec la clé de l'état, sur cette clé seule. Il n'écrit rien, et le plan tourne avec `-lock=false` pour ne même pas écrire le fichier de verrou. Aucun fichier de plan n'est produit (`-out` est refusé), donc aucun ne peut être appliqué ni publié.

Le test S17 (`tests/static/s17-workflows.sh`) tient ce fichier à une règle plus stricte que les autres workflows : `pull_request` seul, une seule demande de jeton OIDC, faite par le job, un environnement, une garde contre les forks par identifiant numérique du dépôt, un job inerte tant que `GCP_PLAN_SERVICE_ACCOUNT` est vide, les seules commandes `version`, `init` et `plan`. Il refuse toujours tout `apply` et tout `destroy`, dans ce workflow comme dans les autres.

### Pourquoi pas d'apply en CI

Le principe X de CELIAN tient en une phrase : aucune dépense cloud sans accord explicite. L'apply est le geste qui coûte de l'argent, et c'est vous qui le décidez, depuis votre terminal. Aucun compte de ce dépôt n'a les droits d'écriture.

Si vous voulez quand même un apply automatisé, la forme la plus sûre est un workflow à part, sur `push` vers `main` seulement, avec son propre environnement GitHub à relecteurs requis, son propre compte de service dont les droits d'écriture sont liés à ce fournisseur et à cet environnement, et jamais le compte de plan. Rien de cela n'est livré : S17 refuse un apply dans ce dépôt, et il faudra le modifier en toute connaissance de cause.

### Risque restant du plan sur PR

Un plan exécute le code de la PR avec les droits du compte de plan, et ce compte déchiffre l'état. Quelqu'un qui peut pousser une branche du dépôt peut donc tenter d'y lire des données. Les barrières, et leurs trous :

- La politique S15 `tofu_untrusted_code` refuse dans chaque racine : un provider hors de la liste du verrou (`google`, `random`), une source de données ou une ressource éphémère hors de la liste de celles que la couche utilise, tout argument du bloc `provider "google"` autre que `project`, `region`, `billing_project`, `user_project_override` et `default_labels` (un `*_custom_endpoint` enverrait le jeton ailleurs), `nonsensitive(`, `terraform_remote_state`, tout bloc `provisioner` ou `local-exec`. Son trou : elle ne tourne que dans `task check`, donc une PR qui modifie aussi la politique, son test ou le workflow la franchit, et rien d'automatique ne l'arrête avant le plan.
- L'environnement : un relecteur approuve chaque exécution. Son trou : tout dépend de ce qu'il lit, et de la règle elle-même (voir l'étape 5, point 3). Sans règle, il n'y a pas de barrière.
- La lecture seule du compte. Son trou : lire est déjà beaucoup. Le compte lit l'état chiffré et le déchiffre, il lit des métadonnées de tout ce que la couche crée, et « viewer » ne veut pas dire « métadonnées seules » : `roles/cloudsql.viewer` contient `cloudsql.backupRuns.export` (page des rôles Cloud SQL, <https://docs.cloud.google.com/iam/docs/roles-permissions/cloudsql>, lue le 2026-12-01). La variable `plan_reader_extra_roles` accepte tout rôle dont le dernier mot finit par `viewer`, `Viewer` ou `reader`, y compris des rôles qui lisent des données : n'y ajoutez rien sans lire la liste des permissions du rôle.

Consigne au relecteur de l'environnement : lisez tout le diff de la PR, pas seulement `gcp/envs/` et `gcp/modules/`. Ouvrez aussi `.github/`, `tests/tools/install.sh`, `tests/tools/SHA256SUMS`, `.terraform.lock.hcl` et `gcp/policy/`, et cherchez les mots `provider`, `nonsensitive`, `data`, `backend` et `encryption`. Un changement de ces fichiers dans une PR qui ne touche pas à la couche est un motif de refus.

N'activez pas ce workflow sur un dépôt dont des collaborateurs en écriture ne sont pas de confiance : ils peuvent pousser une branche, ouvrir la PR et, si le relecteur approuve vite, lire l'état. Le seul garde-fou est alors le relecteur.

Activez les journaux d'accès aux données (Data Access) de Cloud Storage et de Cloud KMS dans le projet : la page <https://docs.cloud.google.com/logging/docs/audit>, lue le 2026-12-01, dit qu'ils sont désactivés par défaut sauf pour BigQuery. Elle ne confirme pas ici la prise en charge de chaque service : vérifiez Storage et KMS dans la liste des services de la page. Sans eux, une lecture de l'état par le compte de plan ne laisse aucune trace.

Les logs du plan montrent les noms des ressources : sur un dépôt public, ils sont publics. OpenTofu n'affiche pas les valeurs que le provider marque sensibles, et affiche les autres.

## Le verrou de l'état

Le plan de la CI ne prend aucun verrou. Un apply lancé chez vous en prend un : le backend crée un objet `<prefix>/<nom>.tflock` dans le bucket, avec une création conditionnelle, et le retire à la fin. Une exécution interrompue le laisse en place, et la suivante refuse de démarrer ; `tofu force-unlock <ID>` le retire, après vous être assuré qu'aucun apply ne tourne. Source : le code du backend gcs d'OpenTofu (`internal/backend/remote-state/gcs` du dépôt opentofu/opentofu), lu le 2026-12-01.

## Ce que la racine d'amorçage décide, et pourquoi

- Versionnement du bucket, soft delete désactivé. OpenTofu recommande vivement le versionnement du bucket de l'état (<https://opentofu.org/docs/language/settings/backends/gcs/>, lue le 2026-12-01). Google recommande le soft delete plutôt que le versionnement contre les suppressions, et dit que les deux peuvent coexister (<https://docs.cloud.google.com/storage/docs/object-versioning>, lue le 2026-12-01). Le soft delete garde un objet écrasé ou supprimé de 7 à 90 jours seulement, et le facture comme du stockage (<https://docs.cloud.google.com/storage/docs/soft-delete>, lue le 2026-12-01). Le versionnement garde l'historique aussi longtemps qu'on le veut, et une règle de cycle de vie le borne : un état ancien est supprimé quand 30 versions plus récentes existent, parce que chaque version non courante est facturée au tarif qu'avait l'objet vivant, et qu'aucune limite du nombre de versions n'existe par défaut (même page). Deux mécanismes pour quelques kilo-octets d'état auraient payé deux fois la même protection.
- Accès uniforme et prévention d'accès public imposée sur le bucket, `force_destroy` à faux, `prevent_destroy` sur le bucket, l'anneau et la clé. Une clé Cloud KMS ne se supprime pas : détruire la ressource retire la clé de l'état et détruit ses versions, ce qui rend l'état illisible (provider google 8.12.0, pages `kms_crypto_key` et `kms_key_ring`, lues le 2026-12-01).
- Rotation de la clé tous les 90 jours, la période de l'exemple de la page du provider. Selon Google, une rotation ne désactive ni ne supprime les versions précédentes de la clé, et ne rechiffre pas les données existantes (<https://docs.cloud.google.com/kms/docs/key-rotation>, lue le 2026-12-01). Cette page ne dit pas qu'un chiffré nomme la version qui l'a produit : qu'un état écrit avant une rotation reste lisible après n'est pas prouvé.
- Pas de chiffrement côté serveur par clé gérée sur le bucket. OpenTofu chiffre lui-même l'état et les plans avant l'envoi, avec une clé de données que cette clé Cloud KMS protège. Trivy signale ce choix (AVD-GCP-0066, gravité LOW), et le commentaire de `state.tf` le justifie à la relecture de sécurité.
- Compte de plan plutôt qu'accès direct du principal fédéré. Google conseille l'accès direct d'abord et l'emprunt d'un compte en secours pour les API qui ne l'acceptent pas (<https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines>, lue le 2026-12-01). Aucune page lue ne dit quelles API du plan l'acceptent : le compte est gardé, et l'essai de l'accès direct se fait en donnant les mêmes rôles au principal et en retirant l'entrée `service_account` du workflow.

## Ce qui n'est pas prouvé sans un vrai apply

Rien de ce dépôt n'a tourné contre Google Cloud. Les contrôles statiques (`task check`) vérifient la forme du code, pas son effet. À constater au premier apply, par vous :

- L'ordre d'activation des API et leur délai de propagation. Le provider dit que `google_project_service` demande Service Usage, actif par défaut dans un projet. Aucune page lue ne fixe un ordre ni un délai : si l'apply de `bootstrap/` échoue juste après l'activation d'une API, relancez-le.
- Le nom `storage.googleapis.com` comme nom de service de Cloud Storage. Il vient de l'hôte de l'API, qu'aucune page lue ne confirme comme nom de service. Si l'activation le refuse, retirez la ligne de `apis.tf` et notez-le.
- Le délai de propagation des droits IAM et de la fédération : un `403` dans la minute qui suit l'apply de `bootstrap/` n'est pas une erreur du code.
- Les quotas : ni ceux de GKE, de Cloud SQL ou de Memorystore dans votre région, ni ceux d'un projet neuf. Aucune source lue ne les chiffre pour ce projet.
- Les rôles de lecture du compte de plan. Ceux de `bootstrap/identity.tf` ont leur nom et leur description lus ; manquent, faute de nom lu, la lecture des réseaux, sous-réseaux et adresses de Compute Engine, celle de la politique de connexion de Network Connectivity (la page n'a pas de rôle de lecture pour elle), celle des comptes de service et celle de la politique IAM du projet. Le premier plan de la CI répondra `403` sur ceux-là. Lisez l'erreur, trouvez le rôle de lecture qui porte la permission refusée, et passez-le par `TF_VAR_plan_reader_extra_roles` (une liste, par exemple `'["roles/<service>.viewer"]'`) puis relancez l'apply de `bootstrap/`. La variable n'accepte que des rôles de lecture, et la politique S15 refuse tout rôle absent de sa liste fermée : ajouter un rôle de façon durable passe par une modification relue de `gcp/policy/tofu_bootstrap.rego`.
- Que le rôle de lecture du bucket suffit à `tofu init` et à `tofu plan -lock=false`. La page du backend gcs demande Storage Object Admin sur le bucket. Le rôle de lecture que ce dépôt donne (`roles/storage.objectViewer`) n'a pas été essayé.
- Que `roles/container.viewer` ne lit aucun Secret Kubernetes. La description lue dit « read-only access to resources within GKE clusters, such as nodes, pods, and GKE API objects » : la relecture de sécurité le vérifie.
- Qu'un état écrit avant une rotation de la clé reste lisible après (voir plus haut), et que le fournisseur de clé d'OpenTofu n'a pas besoin d'un droit de plus que le chiffrement et le déchiffrement. Le code lu appelle Encrypt, puis Decrypt quand l'état porte déjà une clé de données : c'est ce qui motive les deux droits, pas une preuve qu'ils suffisent.
- Qu'un `tofu plan` de la CI passe de bout en bout : jeton OIDC, échange, emprunt du compte, lecture de l'état chiffré, rafraîchissement de chaque ressource. Chaque maillon est décrit par une source, aucun n'a été mis en série.

## Sources

Lues le 2026-12-01. Les citations viennent des pages officielles ou du code des dépôts cités, relues à la source avant d'entrer ici.

- Google Cloud : création de projet, liaison de facturation, identifiants locaux, fédération pour les pipelines de déploiement, versionnement et soft delete de Cloud Storage, rôles IAM par service (`docs.cloud.google.com/iam/docs/roles-permissions/<service>`).
- GitHub : référence OIDC (<https://docs.github.com/en/actions/reference/security/oidc>), gestion des environnements, manuel de `gh variable set`.
- OpenTofu : backend gcs, chiffrement de l'état, code du fournisseur de clé `gcp_kms` et du backend gcs.
- provider google 8.12.0 : pages des ressources `google_storage_bucket`, `google_kms_key_ring` et `google_kms_crypto_key`.
- `google-github-actions/auth` : la dernière release publiée est `v3` (2025-09-03), dont le SHA épinglé est celui de `v3.0.0`, `7c6bc770dae815cd3e89ee6cdf493a5fab2cc093`, lu avec `gh api` le 2026-12-01.
