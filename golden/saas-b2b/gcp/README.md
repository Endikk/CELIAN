# Couche GCP : lancer le projet sur votre propre projet Google Cloud

Ce dossier décrit la cible GCP du projet. CELIAN ne la déploie pas : ni la CI ni un agent ne lancent d'apply. Vous la déployez vous-même, depuis votre terminal, sur votre projet et votre facture. Ce guide donne l'ordre, les commandes, ce qui reste manuel et ce que ce dépôt n'a pas pu prouver sans vrai apply.

Toutes les commandes `tofu apply` de ce guide créent des ressources payantes. Fixez le budget avant, avec la racine `gcp/budget/` ([son README](budget/README.md)), et lisez chaque plan avant de le valider.

## Les trois racines et leur ordre

| Ordre | Dossier | Rôle | Qui le lance |
| --- | --- | --- | --- |
| 1 | `bootstrap/` | API de base, bucket de l'état, clé Cloud KMS, identité de la CI | vous, une fois, avec vos droits |
| 2 | `budget/` | alerte budget du projet | vous, avec un rôle sur le compte de facturation |
| 3 | `tofu/` | réseau, GKE Autopilot, Cloud SQL, Memorystore, Secret Manager, Config Sync | vous |

La racine `bootstrap/` passe en premier parce que les deux autres lisent son bucket et sa clé dès leur `tofu init`. Aucune des deux ne peut les créer : un état a besoin de son bucket avant le premier init.

L'état de `bootstrap/` reste en local, dans `terraform.tfstate` à côté de ses fichiers. Git l'ignore. Il ne contient aucun secret : la racine n'a ni valeur éphémère ni attribut en écriture seule, seulement des noms, des identifiants et des droits. Gardez ce fichier. Sans lui, OpenTofu ne sait plus que le bucket, la clé et le compte lui appartiennent, et il faut les réimporter un par un.

## Projet neuf, pas à pas

### 1. Le projet et la facturation (manuel)

Créez le projet, dans la console ou avec `gcloud projects create <PROJECT_ID>`. L'identifiant fait de 6 à 30 caractères, en minuscules, chiffres et tirets, commence par une lettre et ne finit pas par un tiret. Il ne change plus après la création. Source : <https://docs.cloud.google.com/resource-manager/docs/creating-managing-projects>, lue le 2026-12-01.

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
gh api repos/<OWNER>/<REPO> --jq '.id, .owner.id'
```

La commande affiche deux nombres, l'identifiant du dépôt puis celui du propriétaire. La forme de la réponse est celle de l'API de GitHub, lue le 2026-12-01 sur un dépôt public.

### 4. Amorcer

```bash
cd gcp/bootstrap
export TF_VAR_project_id=<PROJECT_ID>
export TF_VAR_region=<REGION>
export TF_VAR_name=<NAME>
export TF_VAR_github_repository_id=<ID DU DEPOT>
export TF_VAR_github_repository_owner_id=<ID DU PROPRIETAIRE>
export TF_VAR_github_environment=gcp-plan
tofu init -lockfile=readonly
tofu plan
```

`<NAME>` est le nom court du projet, le même que dans `tofu/`. `<REGION>` est la région de la pile : le bucket et l'anneau de clés y sont créés. Lisez le plan : il doit ajouter les API, le bucket, l'anneau et la clé, le pool, le fournisseur et le compte de plan, leurs droits, et ne rien détruire. Quand il est conforme, vous lancez l'apply vous-même :

```bash
tofu apply
tofu output
```

Les quatre sorties sont celles dont la suite a besoin : `state_bucket`, `state_encryption_key`, `workload_identity_provider`, `plan_service_account`. Aucune n'est un secret.

Si l'apply échoue sur une API ou sur un droit juste après leur création, relancez-le. L'ordre d'activation des API et le délai de propagation des droits ne sont pas prouvés (voir la dernière section).

### 5. L'environnement GitHub et les variables de la CI (manuel)

**Sur un dépôt privé en GitHub Free, les environnements n'existent pas : n'activez pas `gcp-plan.yml`.** Sans environnement, aucun relecteur n'approuve le plan, et la fédération refuse de toute façon un jeton sans l'environnement `gcp-plan`. À la place : supprimez `.github/workflows/gcp-plan.yml` du dépôt, sautez cette étape 5, et lancez le plan depuis votre terminal avec vos droits (`tofu plan -var-file=plan.tfvars`, étape 6) avant chaque fusion d'une PR qui touche `gcp/tofu/`. Ou passez le dépôt en public, ou choisissez une offre GitHub qui permet les environnements sur un dépôt privé : la page lue ne nomme pas les offres, vérifiez la vôtre. Le reste du guide ne change pas.

Le workflow `gcp-plan.yml` lance un `tofu plan` sur chaque PR qui touche `gcp/tofu/`. Un plan lit l'état, qui contient des secrets : un relecteur doit donc approuver chaque exécution après avoir lu le diff de la PR.

1. Dans GitHub : Settings, Environments, New environment, puis le nom `gcp-plan` (la valeur de `TF_VAR_github_environment` ci-dessus).
2. Cochez Required reviewers et nommez au plus 6 personnes ou équipes ; une seule suffit à approuver. Cochez Prevent self-review si l'auteur d'une PR ne doit pas approuver son propre plan.

Source : <https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments>, lue le 2026-12-01. La même page dit que les comptes GitHub Free ne configurent d'environnements que pour des dépôts publics : sur un dépôt privé en offre gratuite, cette protection n'existe pas, et le workflow ne doit pas être activé tel quel.

Puis les variables du dépôt, depuis les sorties de l'étape 4 :

```bash
gh variable set TOFU_STATE_BUCKET --body "<state_bucket>"
gh variable set GCP_WORKLOAD_IDENTITY_PROVIDER --body "<workload_identity_provider>"
gh variable set GCP_PLAN_SERVICE_ACCOUNT --body "<plan_service_account>"
gh variable set TOFU_VARS < plan.tfvars
```

Syntaxe de `gh variable set` : <https://cli.github.com/manual/gh_variable_set>, lue le 2026-12-01. Ce sont des variables, pas des secrets : le workflow n'utilise aucun secret, et GitHub montre leur valeur à qui lit le dépôt. `TOFU_VARS` est le texte du fichier de variables de `tofu/`. Un exemple, sans valeur réelle :

```hcl
project_id                        = "<PROJECT_ID>"
region                            = "<REGION>"
name                              = "<NAME>"
state_encryption_key              = "<state_encryption_key>"
database_tier                     = "<tier validé avec FINOPS>"
database_disk_autoresize_limit_gb = <limite en Go>
database_retained_backups         = <nombre>
owner                             = "<propriétaire>"
env                               = "<environnement>"
ttl                               = "<date AAAA-MM-JJ>"
app_namespace                     = "<namespace>"
app_service_account               = "<compte de service Kubernetes>"
```

N'y mettez pas `deletion_protection` : la valeur par défaut, vraie, reste celle du plan. Aucune taille n'est conseillée ici, parce que le dépôt n'a pas d'estimation de coût exploitable (voir `budget/README.md`).

### 6. Le budget, puis la racine principale

Appliquez la racine `budget/` en suivant [son README](budget/README.md), avant la racine principale. Puis, pour `tofu/` :

```bash
cd ../tofu
tofu init -lockfile=readonly -backend-config="bucket=<state_bucket>"
```

Seul `bucket` passe par `-backend-config`. Ne passez jamais `prefix` : il est écrit dans `versions.tf` (valeur `main`), et une valeur de la ligne de commande l'écraserait sans trace. Après l'init, relisez `.terraform/terraform.tfstate` et vérifiez `prefix = "main"`.

Écrivez ensuite vos valeurs dans un fichier `plan.tfvars` de votre poste, hors du dépôt (le même contenu que `TOFU_VARS`), puis :

```bash
tofu plan -var-file=plan.tfvars
```

L'apply de cette racine est votre choix, sur votre terminal : lisez le plan en entier, puis lancez `tofu apply -var-file=plan.tfvars` quand vous l'acceptez. Le démontage à deux temps est décrit dans [le README du projet](../README.md#démontage-en-deux-temps). Après l'apply, les valeurs que seul l'apply produit (hôte et autorité de Cloud SQL et de Memorystore) se recopient dans `k8s/values/`, dans une PR relue, comme le dit le README du projet.

## La CI : un plan sur PR, jamais d'apply

`gcp-plan.yml` lance `tofu init` puis `tofu plan -lock=false` sur une PR, sous l'identité du compte `<NAME>-plan` obtenue par la fédération : GitHub remet au job un jeton OIDC de courte durée, le fournisseur de `bootstrap/` l'échange, et aucune clé de compte de service n'existe nulle part. Le fournisseur n'accepte que :

- le dépôt et son propriétaire, par leur identifiant numérique ;
- l'événement `pull_request` : un push, une exécution planifiée ou manuelle n'obtient rien ;
- l'environnement `gcp-plan`, donc un job que ses relecteurs ont approuvé.

Le compte de plan ne lit que : des rôles de lecture par service, la lecture du bucket de l'état, et le chiffrement et le déchiffrement avec la clé de l'état, sur cette clé seule. Il n'écrit rien, et le plan tourne avec `-lock=false` pour ne même pas écrire le fichier de verrou. Aucun fichier de plan n'est produit (`-out` est refusé), donc aucun ne peut être appliqué ni publié.

Le test S17 (`tests/static/s17-workflows.sh`) tient ce fichier à une règle plus stricte que les autres workflows : `pull_request` seul, une seule demande de jeton OIDC, faite par le job, un environnement, une garde contre les forks, les seules commandes `version`, `init` et `plan`. Il refuse toujours tout `apply` et tout `destroy`, dans ce workflow comme dans les autres.

### Pourquoi pas d'apply en CI

Le principe X de CELIAN tient en une phrase : aucune dépense cloud sans accord explicite. L'apply est le geste qui coûte de l'argent, et c'est vous qui le décidez, depuis votre terminal. Aucun compte de ce dépôt n'a les droits d'écriture.

Si vous voulez quand même un apply automatisé, la forme la plus sûre est un workflow à part, sur `push` vers `main` seulement, avec son propre environnement GitHub à relecteurs requis, son propre compte de service dont les droits d'écriture sont liés à ce fournisseur et à cet environnement, et jamais le compte de plan. Rien de cela n'est livré : S17 refuse un apply dans ce dépôt, et il faudra le modifier en toute connaissance de cause.

### Risque restant du plan sur PR

Un plan exécute le code de la PR avec les droits du compte de plan. Quelqu'un qui peut pousser une branche pourrait y ajouter une source de données `external` ou modifier le workflow, pour lire l'état avec ce compte. Trois barrières : la politique S15 `tofu_untrusted_code`, qui refuse dans chaque racine tout provider hors de la liste du verrou (`google`, `random`), les sources de données `external` et `http`, `terraform_remote_state` (vers n'importe quel backend) et tout bloc `provisioner` ou `local-exec` ; l'environnement, dont un relecteur lit le diff avant d'approuver ; et la lecture seule du compte. La politique ne tourne que dans `task check`, donc une PR qui modifierait aussi le workflow ou le contrôle ne la franchit pas seule : seul le relecteur le voit. Les deux autres ne valent que si le relecteur lit vraiment le diff. Les logs du plan montrent les noms des ressources : sur un dépôt public, ils sont publics. OpenTofu n'affiche pas les valeurs que le provider marque sensibles, et affiche les autres.

## Le verrou de l'état

Le plan de la CI ne prend aucun verrou. Un apply lancé chez vous en prend un : le backend crée un objet `<prefix>/<nom>.tflock` dans le bucket, avec une création conditionnelle, et le retire à la fin. Une exécution interrompue le laisse en place, et la suivante refuse de démarrer ; `tofu force-unlock <ID>` le retire, après vous être assuré qu'aucun apply ne tourne. Source : le code du backend gcs d'OpenTofu (`internal/backend/remote-state/gcs` du dépôt opentofu/opentofu), lu le 2026-12-01.

## Ce que la racine d'amorçage décide, et pourquoi

- Versionnement du bucket, soft delete désactivé. OpenTofu recommande vivement le versionnement du bucket de l'état (<https://opentofu.org/docs/language/settings/backends/gcs/>, lue le 2026-12-01). Google recommande le soft delete plutôt que le versionnement contre les suppressions, et dit que les deux peuvent coexister (<https://docs.cloud.google.com/storage/docs/object-versioning>, lue le 2026-12-01). Le soft delete garde un objet écrasé ou supprimé de 7 à 90 jours seulement, et le facture comme du stockage (<https://docs.cloud.google.com/storage/docs/soft-delete>, lue le 2026-12-01). Le versionnement garde l'historique aussi longtemps qu'on le veut, et une règle de cycle de vie le borne : un état ancien est supprimé quand 30 versions plus récentes existent, parce que chaque version non courante est facturée au tarif qu'avait l'objet vivant, et qu'aucune limite du nombre de versions n'existe par défaut (même page). Deux mécanismes pour quelques kilo-octets d'état auraient payé deux fois la même protection.
- Accès uniforme et prévention d'accès public imposée sur le bucket, `force_destroy` à faux, `prevent_destroy` sur le bucket, l'anneau et la clé. Une clé Cloud KMS ne se supprime pas : détruire la ressource retire la clé de l'état et détruit ses versions, ce qui rend l'état illisible (provider google 8.12.0, pages `kms_crypto_key` et `kms_key_ring`, lues le 2026-12-01).
- Rotation de la clé tous les 90 jours, la période de l'exemple de la page du provider. Selon Google, une rotation ne désactive ni ne supprime les versions précédentes de la clé, et ne rechiffre pas les données existantes (<https://docs.cloud.google.com/kms/docs/key-rotation>, lue le 2026-12-01). Cette page ne dit pas qu'un chiffré nomme la version qui l'a produit : qu'un état écrit avant une rotation reste lisible après n'est pas prouvé.
- Pas de chiffrement côté serveur par clé gérée sur le bucket. OpenTofu chiffre lui-même l'état et les plans avant l'envoi, avec une clé de données que cette clé Cloud KMS protège. Trivy signale ce choix (AVD-GCP-0066, gravité LOW), et le commentaire de `state.tf` le justifie à [SECU].
- Compte de plan plutôt qu'accès direct du principal fédéré. Google conseille l'accès direct d'abord et l'emprunt d'un compte en secours pour les API qui ne l'acceptent pas (<https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines>, lue le 2026-12-01). Aucune page lue ne dit quelles API du plan l'acceptent : le compte est gardé, et l'essai de l'accès direct se fait en donnant les mêmes rôles au principal et en retirant l'entrée `service_account` du workflow.

## Ce qui n'est pas prouvé sans un vrai apply

Rien de ce dépôt n'a tourné contre Google Cloud. Les contrôles statiques (`task check`) vérifient la forme du code, pas son effet. À constater au premier apply, par vous :

- L'ordre d'activation des API et leur délai de propagation. Le provider dit que `google_project_service` demande Service Usage, actif par défaut dans un projet. Aucune page lue ne fixe un ordre ni un délai : si l'apply de `bootstrap/` échoue juste après l'activation d'une API, relancez-le.
- Le nom `storage.googleapis.com` comme nom de service de Cloud Storage. Il vient de l'hôte de l'API, qu'aucune page lue ne confirme comme nom de service. Si l'activation le refuse, retirez la ligne de `apis.tf` et notez-le.
- Le délai de propagation des droits IAM et de la fédération : un `403` dans la minute qui suit l'apply de `bootstrap/` n'est pas une erreur du code.
- Les quotas : ni ceux de GKE, de Cloud SQL ou de Memorystore dans votre région, ni ceux d'un projet neuf. Aucune source lue ne les chiffre pour ce projet.
- Les rôles de lecture du compte de plan. Ceux de `bootstrap/identity.tf` ont leur nom et leur description lus ; manquent, faute de nom lu, la lecture des réseaux, sous-réseaux et adresses de Compute Engine, celle de la politique de connexion de Network Connectivity (la page n'a pas de rôle de lecture pour elle), celle des comptes de service et celle de la politique IAM du projet. Le premier plan de la CI répondra `403` sur ceux-là. Lisez l'erreur, trouvez le rôle de lecture qui porte la permission refusée, et passez-le par `TF_VAR_plan_reader_extra_roles` (une liste, par exemple `'["roles/<service>.viewer"]'`) puis relancez l'apply de `bootstrap/`. La variable n'accepte que des rôles de lecture, et la politique S15 refuse tout rôle absent de sa liste fermée : ajouter un rôle de façon durable passe par une modification relue de `gcp/policy/tofu_bootstrap.rego`.
- Que le rôle de lecture du bucket suffit à `tofu init` et à `tofu plan -lock=false`. La page du backend gcs demande Storage Object Admin sur le bucket. Le rôle de lecture que ce dépôt donne (`roles/storage.objectViewer`) n'a pas été essayé.
- Que `roles/container.viewer` ne lit aucun Secret Kubernetes. La description lue dit « read-only access to resources within GKE clusters, such as nodes, pods, and GKE API objects » : [SECU] vérifie.
- Qu'un état écrit avant une rotation de la clé reste lisible après (voir plus haut), et que le fournisseur de clé d'OpenTofu n'a pas besoin d'un droit de plus que le chiffrement et le déchiffrement. Le code lu appelle Encrypt, puis Decrypt quand l'état porte déjà une clé de données : c'est ce qui motive les deux droits, pas une preuve qu'ils suffisent.
- Qu'un `tofu plan` de la CI passe de bout en bout : jeton OIDC, échange, emprunt du compte, lecture de l'état chiffré, rafraîchissement de chaque ressource. Chaque maillon est décrit par une source, aucun n'a été mis en série.

## Sources

Lues le 2026-12-01. Les citations viennent des pages officielles ou du code des dépôts cités, relues à la source avant d'entrer ici.

- Google Cloud : création de projet, liaison de facturation, identifiants locaux, fédération pour les pipelines de déploiement, versionnement et soft delete de Cloud Storage, rôles IAM par service (`docs.cloud.google.com/iam/docs/roles-permissions/<service>`).
- GitHub : référence OIDC (<https://docs.github.com/en/actions/reference/security/oidc>), gestion des environnements, manuel de `gh variable set`.
- OpenTofu : backend gcs, chiffrement de l'état, code du fournisseur de clé `gcp_kms` et du backend gcs.
- provider google 8.12.0 : pages des ressources `google_storage_bucket`, `google_kms_key_ring` et `google_kms_crypto_key`.
- `google-github-actions/auth` : la dernière release publiée est `v3` (2025-09-03), dont le SHA épinglé est celui de `v3.0.0`, `7c6bc770dae815cd3e89ee6cdf493a5fab2cc093`, lu avec `gh api` le 2026-12-01.
