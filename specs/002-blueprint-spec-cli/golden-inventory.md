# Inventaire du golden repo

Écrit le 2026-12-02 par [DEV] (T052), sur la branche `feat/p3-s6`, depuis `git ls-files golden/saas-b2b` : 755 fichiers. Les chiffres de la section « Ce qui a été compté » viennent de `grep` et de `git ls-files` lancés sur cette branche, au 2026-12-02 : le test ne les recompte pas et ils peuvent dériver. Il tient en phase le fichier [`blueprints/saas-b2b-inventory.yaml`](../../blueprints/saas-b2b-inventory.yaml) : un fichier sans motif, un motif mort, une couche fausse ou une valeur de variable laissée dans un fichier non gabarit font échouer le hook `blueprint-tests`. Tâches : T050 à T053. La relecture [ARCHI] (T054) s'écrit en dernière section.

## Ce qui a été compté

| Mesure | Valeur |
| --- | --- |
| Fichiers du golden repo | 755 (la tâche T051 en annonçait 718 : écart E6-1) |
| Couche commune, `local/`, `gcp/` | 336, 166, 253 |
| Motifs de l'inventaire | 111, dont 90 listes explicites de fichiers particuliers et 21 globs larges |
| Fichiers gabarits (donc `.jinja` dans le blueprint) | 164, soit 21,7 % des fichiers |
| Gabarits par couche | 83 communs, 62 `local`, 19 `gcp` |
| Gabarits par propriétaire | 146 au blueprint, 18 au projet (11 fichiers de `src/`, `CODEOWNERS`, 5 de `gcp/k8s/` et `security/scan-exceptions.yaml`) ; `x01` reste à CELIAN |
| Gabarits qui portent une syntaxe Jinja de leur cru (`{{`, `{%`, `{#`) donc `{% raw %}` | 20 |
| Gabarits qui portent un digest d'image | 13, tous des fichiers de test |
| Fichiers qui n'existent que pour une cible (`when_targets`) | 47 : 30 `gcp`, 14 `local`, 3 qui veulent les deux |
| Fichiers du profil `standard` seulement | 42 |
| Fichiers qui nomment le projet sans devenir gabarit | 11, dont 4 manifestes à qui l'inventaire demande une extraction |

La règle de couche suit le chemin à la racine : `local/` donne `local`, `gcp/` donne `gcp`, le reste est commun. Le dossier `k8s/overlays/local/` est donc commun par son chemin, et l'inventaire le marque `when_targets: [local]`.

## Valeurs répétées devenues variables

Chaque variable porte une expression de recherche, et le test échoue si un fichier la contient sans être gabarit qui la nomme, ou s'il est gabarit qui la nomme sans la contenir.

| Variable | Champ de la spec | Valeur du golden | Fichiers gabarits |
| --- | --- | --- | --- |
| `project_name` | `project.name` | `saas-b2b` (et `<NAME>` dans `gcp/README.md`) | 140 |
| `targets` | `targets` | chemins `local/` et `gcp/`, tâches `local:` et `gcp:`, dans les fichiers communs toujours présents | 38 |
| `owners` | `project.owners` | `@Endikk` | 1 (`.github/CODEOWNERS`, deux lignes) |
| `gcp_project_id` | `gcp.project_id` | le marqueur `PROJECT_ID` (aucun identifiant réel dans le golden) | 4 |
| `gcp_region` | `gcp.region` | le marqueur `<REGION>` (aucune région hors fixtures de test) | 1 |
| `repository` | absent du schéma avant T053 | le marqueur `OWNER/REPO` | 2 |

Ce que l'inventaire prouve, variable par variable.

**Le nom du projet** est la valeur la plus répétée : 531 occurrences de `saas-b2b` dans 149 fichiers (le marqueur `<NAME>` de `gcp/README.md` en ajoute trois autres : 152 fichiers au total). Il apparaît sous ces formes dérivées, avec le nombre d'occurrences relevé : `saas-b2b` seul (195, espace de noms, nom de Gateway et de GatewayClass, nom du cluster), `saas-b2b.invalid` (128, hôte réservé des images construites), `saas-b2b-mirror` (31, conteneur et volume du miroir), `saas-b2b-api` et `saas-b2b-front` (14 et 13, audience du jeton, identifiant du client OIDC, nom du paquet), `kind-saas-b2b` (8, contexte kubectl), `invalid.saas-b2b.role` et `.launch` (12, étiquettes), `<service>.saas-b2b.svc` (11, noms DNS dans le cluster), `saas-b2b-sync` et `saas-b2b-sync-cluster` (11, rôles de Config Sync), `saas-b2b-require-requests` (8, politique d'admission), les noms de secrets de Secret Manager. Aucune variable de plus n'est nécessaire : tout se déduit de `project_name`. Le gabarit écrira `{{ project_name }}` et ses suffixes.

**Le nom de projet est aussi dans le code de l'application d'exemple** (11 fichiers de `src/` : audience et nom de client de l'API, identifiant de client du front, nom du paquet et du `package-lock.json`). Ces fichiers sont au projet (`_skip_if_exists`, RS-05) mais gabarits : le nom s'écrit une fois, à la première génération. L'identifiant de client `saas-b2b-front` doit rester égal à celui du realm Keycloak (`local/identity/realm/app.json`) : les deux se rendent depuis la même variable.

**Les noms d'hôte** ne demandent aucun champ. L'hôte du Gateway local est `localhost` partout (routes `keycloak` et `mail`), constant. Les hôtes qui dépendent du projet sont `<nom>.invalid` (hôte réservé, déduit de `project_name`) et `<service>.<nom>.svc`. L'hôte et l'autorité de certification des services managés de GCP (`gcp/k8s/values/`) sont écrits par l'utilisateur après le premier `apply`, depuis les sorties d'OpenTofu : ce ne sont pas des valeurs de la spec.

**Les propriétaires** n'apparaissent que dans `CODEOWNERS`, sur la ligne de tête et sur la ligne de `/gcp/k8s/values/`. Cette seconde ligne disparaît d'un rendu sans cible `gcp`, ce qui fait de `CODEOWNERS` un gabarit de `owners` et de `targets`.

**Les identifiants GCP** : le golden ne contient ni identifiant de projet ni région. `gcp/tofu/variables.tf` les reçoit comme variables OpenTofu que l'utilisateur passe (`project_id`, `region`, `name`). Seuls le marqueur `PROJECT_ID` (valeurs de `gcp/k8s/values/`, exemples de `gcp/README.md`, 4 fichiers) et `<REGION>` (exemple de `gcp/README.md`) deviennent des variables : le blueprint y écrira ceux de la spec. Les 4 fichiers où `PROJECT_ID` reste tel quel sont des textes que le rendu ne change pas : la politique `gcp_values.rego` et son test, qui l'acceptent comme marqueur, le script `s31`, et le manifeste de Config Sync, texte amont. Les valeurs réelles de `plan.tftest.hcl` (`europe-west9`, `celian-test-project`) sont des fixtures de test et restent.

**Le dépôt Git** : `gcp/k8s/bootstrap/root-sync.yaml` écrit `ssh://git@github.com/OWNER/REPO.git`, l'adresse que Config Sync lit, et `gcp/README.md` écrit `<OWNER>/<REPO>` dans la commande `gh api`. Aucun champ de la spec v1 ne la porte, et le propriétaire de code (`project.owners`) ne la donne pas : c'est un compte ou une équipe, pas le dépôt. C'est le seul champ de projet que l'inventaire trouve manquant au schéma. T053 l'ajoute (`project.repository`, facultatif).

## Les valeurs de `platform.yaml` restent des constantes

Le contrat de disposition proposait `kubernetes_minor`, `postgres_major` et `cache_engine_line` comme questions du modèle Copier. L'inventaire ne le confirme pas. Chacune de ces valeurs est répétée dans des fichiers qui portent un tag et son digest, ou un littéral lié à la version :

| Valeur | Fichiers qui la répètent |
| --- | --- |
| `kubernetes_minor` `1.36` | `platform.yaml`, `local/kind/cluster.yaml` (`kindest/node:v1.36.4@sha256:...`) |
| `postgres_major` `18` | `platform.yaml`, `local/data/statefulset.yaml` (`postgres:18.7-trixie@sha256:...`), `gcp/tofu/database.tf` (`POSTGRES_18`, un littéral que Trivy lit) |
| `cache_engine_line` `9.1` | `platform.yaml`, `local/data/cache/deployment.yaml` et `probe/job.yaml` (`valkey:9.1.4-alpine@sha256:...`), `gcp/tofu/cache.tf` (`VALKEY_9_1`) |

Un digest n'est valable que pour sa version, et la règle RS-02 interdit un digest dans un fichier `.jinja`. La seule lecture cohérente : ces trois valeurs sont fixées par le commit du blueprint, que Renovate met à jour avec les digests, et S21 garde les fichiers d'accord. Ce ne sont pas des variables, la spec n'en choisit aucune (le contrat le disait déjà : la CLI les tient « à partir du catalogue et du blueprint »). L'inventaire les liste sous `shared_values`, avec `decision: constant`, et le test vérifie que chaque fichier cité contient la valeur et n'est pas un gabarit. La liste des questions de `copier.yml` (contrat de disposition) perd donc ces trois noms ; c'est une correction à porter par l'ADR 020 (disposition), pas par ce fichier.

## Fichiers communs branchés sur la cible

38 fichiers communs, toujours présents, nomment un chemin ou une tâche d'une couche. Chacun est un gabarit de `targets`. Ils se rangent en cinq familles :

- la tête du dépôt : `Taskfile.yml` (inclut `local/tasks/` et `gcp/tasks/`, tâches `gcp:` et `local:`), `README.md`, `.pre-commit-config.yaml` (filtres de chemins des hooks), `renovate.json` (gestionnaires), `.betterleaks.toml`, `.github/CODEOWNERS` ;
- les compositions de `k8s/base/` : `api.yaml` et `gateway.yaml` nomment les couches dans leurs commentaires et leurs étiquettes ;
- les politiques Rego communes qui lisent les deux couches : `kustomize_sources`, `no_secret`, `platform_values`, `renovate_rules`, `scan_decision_test`, `scan_exceptions_test` ;
- la politique d'analyse : `security/scan-policy.yaml` et `security/scan-exceptions.yaml` ;
- les scripts de `tests/` qui parcourent `local/` et `gcp/` : `run-static.sh`, `s01`, `s03`, `s08`, `s09`, `s17`, `s18`, `s21`, `s23`, `s26`, `s27`, `s32`, `s34`, `check-renovate-comments.sh`, `install.sh`, `scan-images.sh`, `e27-pulled-images.sh`.

Un deuxième groupe est entièrement propre à une cible, bien que son chemin soit commun. Il n'existe que si la cible est choisie, donc il ne porte pas la variable : `.github/workflows/gcp-plan.yml` et les cas de test `s17-plan-cases/` et `s17-workflow-cases/` pour `gcp` (30 fichiers avec `k8s/overlays/prod/`) ; `.github/workflows/e2e.yml`, `k8s/overlays/local/`, `s32-cases/` et `s34-cases/` pour `local` (14 fichiers) ; `policy/layer_parity*.rego` et `tests/static/s07-parity.sh` pour les deux cibles ensemble (3 fichiers, car un rendu à une seule cible n'a pas de test de parité, contrat de disposition).

Le profil n'est pas une variable du golden : `PROFILE=lite task up` le choisit au démarrage, et les deux profils vivent dans le même arbre (`local/k8s/lite/`, `local/k8s/standard/`). La spec le fixe pourtant (`profile`), et la brique `identity`, la brique `test-mail` et GitOps ne se rendent qu'en `standard` (contrat de la spec v1). L'inventaire marque donc 42 fichiers `only_profile: standard` : `local/identity/`, `local/mail/`, `local/gitops/`, `local/flux/`, `local/vendor/flux/`, les politiques et scripts de ces briques, et leurs tests `e15`, `e29`, `e31` à `e33`, `s10`, `s28`, `s33`, `s35`, `s41`. Un rendu `lite` ne les contient pas. Que le blueprint les retire à la génération ou qu'il garde les deux profils et laisse `task up` choisir reste à décider à l'étape 9 : la liste est prête pour l'un et l'autre.

## Classification du `README.md`

`README.md` va au blueprint pour l'instant, comme gabarit de `project_name` et de `targets` ; la relecture [ARCHI] approuve la scission ci-dessous et demande de la trancher avant l'étape 8 (point 5). Raison : sur ses 370 lignes, le titre et le premier paragraphe seulement sont propres à un projet. Tout le reste (prérequis de `task up`, commandes, profils, couches, sécurité, intégration continue, dépannage) décrit le blueprint et change avec lui ; un `_skip_if_exists` figerait ce texte à la première génération et les correctifs du blueprint n'y parviendraient jamais. Contre-partie : le texte que l'utilisateur ajoute dans ce fichier est exposé à la mise à jour. Proposition pour l'étape 8, à trancher avec [ARCHI] : un `README.md` court, au projet, avec le titre, la description de la spec et un renvoi, et le texte actuel déplacé dans `docs/blueprint.md`, au blueprint. L'épreuve de la mise à jour (R-11) est en phase 4 : l'inventaire retient `blueprint` et ne tranche pas la scission.

## Dette de gabarit

164 fichiers sur 755 deviennent des `.jinja`, 21,7 %. Les 590 autres sont copiés tels quels, sauf `x01` qui reste à CELIAN.

- **Répartition** : 83 communs (dont 38 pour la cible), 62 dans `local/`, 19 dans `gcp/`. 140 le sont pour `project_name`.
- **Où se trouve la dette** : les fixtures et les tests de politiques pèsent le plus. 42 des 62 gabarits de `local/` sont dans `local/tests/` (30) et `local/policy/` (12) (noms de conteneur, de cluster et d'étiquette dans les doublures de `docker` et `kind`). Un test rendu avec un autre nom doit passer : ces fichiers ne peuvent pas rester littéraux.
- **Syntaxe étrangère** : 20 gabarits portent `{{`, `{%` ou `{#` de leur cru (formats de `docker inspect`, Taskfile, expressions de workflow) : leur syntaxe passe dans `{% raw %}`, fichier par fichier ou par bloc.
- **Digest et variable** : 13 gabarits portent aussi un digest d'image. Tous sont des fichiers de test où le digest est une donnée de test (politiques `*_test.rego`, doublures de `local/tests/`) : le champ `digest_extraction` de l'inventaire propose de déplacer ces digests dans un fichier voisin non gabarit si S23 doit les lire dans le rendu. Quatre manifestes cumulaient un digest et le nom du projet, et ne le peuvent pas dans un `.jinja` : `local/data/cache/probe/job.yaml` et `local/identity/setup/job.yaml` (espace de noms écrit en toutes lettres), `local/platform/envoy-proxy.yaml` (nom d'objet), et `local/vendor/envoy-gateway/gateway-helm.yaml` (le rendu du chart garde le nom du projet comme espace de noms). L'inventaire les laisse non gabarits et demande une extraction : espace de noms posé par le transformateur `namespace:` de la kustomization parente pour les trois premiers (à vérifier à l'étape 8), nouveau rendu du chart avec un espace de noms neutre pour le dernier.
- **Chemins de CELIAN** : 7 autres fichiers nomment le projet seulement par le chemin `golden/saas-b2b/` ou par `golden-saas-b2b.yml` (politiques Renovate et de secrets, `s32`, `s37`, `kind_config_test.rego`). Ce chemin n'existe pas dans un projet généré : le texte se reformule (champ `neutralize`). `tests/export/x01-standalone-copy.sh` copie `golden/saas-b2b/` hors de CELIAN pour prouver qu'il est autonome : dans un rendu, il n'a plus d'objet. [ARCHI] a demandé de le retirer du blueprint (point 4 de la relecture) : l'inventaire le range `owner: celian`.
- **Renvois à CELIAN** : 362 fichiers (138 communs, 135 `local`, 89 `gcp`) citent `specs/001-...`, une ADR, `docs/adr` ou `research RS` dans leurs commentaires. Ce n'est pas du nom de projet et FR-012 ne le demande pas : l'inventaire ne les traite pas. Le rendu y ajoute des renvois à des pages que l'utilisateur n'a pas. À décider : garder ces renvois, ou les remplacer par l'adresse publique de CELIAN.

## Ce que T053 ajoute au schéma, et ce qu'il laisse

Un champ : `project.repository`, facultatif, l'adresse `propriétaire/dépôt` du dépôt GitHub qui reçoit le projet. Il est facultatif parce que le dépôt n'existe pas toujours à l'entretien : absent, le rendu garde le marqueur `OWNER/REPO` que le golden a aujourd'hui, et la liste des champs ouverts le dit.

Une borne que l'inventaire trouve et que T053 ne pose pas, parce que ce n'est pas un champ : `gcp/tofu/variables.tf` et `gcp/bootstrap/variables.tf` n'acceptent un `name` que de 4 à 20 caractères (`^[a-z][a-z0-9-]{2,18}[a-z0-9]$`, car `<name>-plan` et `<name>-nodes` doivent tenir dans les 30 caractères d'un identifiant de compte de service), alors que le schéma accepte 3 à 40. Une spec de 25 caractères passe `celian validate` et échoue à `tofu validate`. Question pour le DSI : poser cette borne dans le schéma sous la cible `gcp` ?

## Relecture [ARCHI] du 2026-12-02

Relecture T054, en lecture seule, par [ARCHI]. Elle a relu en détail les fichiers de valeurs et l'inventaire ; les 47 `when_targets` et les 42 `only_profile` sont jugés sur les noms de fichiers et sur un échantillon, pas sur les 755 fichiers. Deux erreurs de rangement, une variable à reprendre, quatre questions. [DEV] a vérifié chaque retour dans le dépôt (2026-12-02) et dit ce qu'il en fait. Les numéros sont ceux de la relecture.

### Corrigé dans l'inventaire (rouge d'abord)

Trois tests nouveaux dans `tests/blueprint/test_inventory.py` ont échoué avant la correction (commit `test(blueprint): require team-owned paths and decisions to be project-owned`) : un chemin que `CODEOWNERS` réserve à l'équipe est au projet ; `scan-exceptions.yaml` et `root-sync.yaml` sont au projet ; `x01` reste à CELIAN.

- Point 1. Fondé. Les quatre fichiers de `gcp/k8s/values/` (`app-config.yaml`, `secret-provider-class.yaml`, `app-ca.yaml`, `kustomization.yaml`) passent à `owner: project`. Ils restent gabarits de `project_name` et de `gcp_project_id`, pour le premier rendu seulement. Le test lit `CODEOWNERS` : toute règle `/chemin/` y oblige désormais le projet à posséder les fichiers dessous. Pas de scission de `kustomization.yaml` : question ouverte plus bas.
- Point 2. Fondé. `gcp/k8s/bootstrap/root-sync.yaml` passe à `owner: project`. L'autre voie de [ARCHI] (rendre `repository` obligatoire sous `gcp`) change le schéma et les 20 exemples qui portent un bloc `gcp` : décision du DSI, voir les questions.
- Point 3. Fondé pour `security/scan-exceptions.yaml`, qui passe à `owner: project` (il quitte le motif qu'il partageait avec `scan-policy.yaml`, resté au blueprint). Non fait, à décider avec le DSI : `renovate.json`, `Taskfile.yml`, `.betterleaks.toml`. Ces trois fichiers restent `blueprint`, donc un `copier update` écrasera ce que l'utilisateur y ajoute.
- Point 4. Fondé. `tests/export/x01-standalone-copy.sh` reçoit un nouveau propriétaire, `celian` : il reste dans CELIAN, n'est jamais rendu, n'est pas gabarit, et les recherches de valeurs l'ignorent. Le test de forme refuse un fichier `celian` gabarit ou porteur de variable.

### Corrigé dans le texte seulement

- Point 7. La déduction des dérivés de `project_name` est confirmée. Le dérivé le plus long relevé, `-require-requests` (17 caractères), donne 57 caractères pour un nom de 40. La limite de 63 caractères que [ARCHI] cite pour un nom Kubernetes n'est pas relue à sa source ici, ni celles de `kind` et de Docker : à vérifier à l'étape 8. La borne de 4 à 20 caractères sous `gcp` reste la question E6-3, ouverte chez le DSI.
- Point 9. Le `why` de la variable `owners` dit désormais que le gabarit écrit `owners | join(' ')` et que l'étiquette OpenTofu `owner` (`^[a-z0-9_-]{1,63}$`) n'est pas dérivable de `owners` : l'utilisateur la saisit.
- Point 10. Fondé. Le schéma exige `gcp.project_id` et `gcp.region` sous la cible `gcp` : le rendu écrit les vraies valeurs dès le premier rendu. Les `why` de `gcp_project_id` et de `gcp_region` sont réécrits. `gcp_values.rego` accepte `PROJECT_ID` ou un identifiant réel dans le chemin d'un secret (expression de la ligne 310) ; un test de rendu à l'étape 10 le confirmera sur un rendu complet.
- Point 11. Fondé. `github_repository_id` et `github_repository_owner_id` (`gcp/bootstrap/variables.tf`) sont des identifiants numériques que l'entretien ne connaît pas. Ils ne vont pas dans la spec : l'utilisateur les passe à OpenTofu. Dit dans le `why` de `repository`.
- Point 12. Rien à changer : `kubernetes_minor`, `postgres_major` et `cache_engine_line` restent des constantes.
- Point 16. Fondé. Les comptes de « Ce qui a été compté » sont écrits à la main : le test recompte les fichiers et les couches, pas ces totaux. L'en-tête le dit et date les chiffres du 2026-12-02. Les comptes de gabarits et de propriétaires sont recalculés après les points 1 à 4 : 164 gabarits (83 communs, 62 `local`, 19 `gcp`), 146 au blueprint, 18 au projet, 140 pour `project_name`. Le calcul est une soustraction à partir des chiffres de départ (un fichier de moins, six fichiers qui changent de propriétaire), pas un nouveau comptage : le test de l'inventaire ne le contredit pas, il ne le vérifie pas non plus.

### Reporté à une étape, sans changement ici

- Point 5. `README.md` : la scission (`README.md` court au projet, texte du blueprint dans `docs/blueprint.md`) est approuvée, à trancher avant l'étape 8. Si le README court est au projet, `project.description` de la spec en est la source (le champ existe et est obligatoire dans `schema/spec.schema.json`). L'inventaire garde `README.md` au blueprint jusqu'à cette décision : un risque pour R-11 tant qu'elle n'est pas prise.
- Point 6. `when_targets` et `only_profile` : cohérents sur les noms lus. Une règle manque pour un projet `gcp` seul : aucun fichier `local/` n'existe et `profile` est absent (le schéma refuse `profile` sans `local`). Rien n'est à faire dans l'inventaire : les 42 fichiers `only_profile` sont tous sous `local/` et les 14 fichiers `when_targets: [local]` ne sont pas rendus sans cette cible. Le test de rendu à une cible, aux étapes 8 à 10, doit couvrir ce cas.
- Point 8. Variable manquante, fondée : `app_namespace` (`gcp/tofu/variables.tf`, sans valeur par défaut) doit égaler le `project_name` écrit dans `gcp/k8s/bootstrap/namespace.yaml`, sinon l'accès aux secrets casse sans message. Il en va de même pour `name`. Correction proposée pour l'étape 10 : le blueprint écrit un `tofu/terraform.tfvars.example` gabarit avec `name` et `app_namespace` égaux à `{{ project_name }}`, ou la politique `gcp_parity` compare les deux. Non ajoutée aux tâches ici.
- Point 13. Fondé : le README écrit (ligne 230) que la couche `gcp` garde `localhost` pour l'hôte des routes. Une spec sans champ de domaine ne produit donc pas un projet GCP joignable. Hors critère d'acceptation, à connaître du DSI.
- Point 14. Je n'ai trouvé ni `images:` ni `newName` dans `k8s/overlays/prod/kustomization.yaml` ni dans `gcp/k8s/values/`. L'hôte des images construites reste `<nom>.invalid`. Question pour [OPS] : où l'utilisateur écrit-il son registre, et est-ce une variable de plus ?
- Point 15. Fondé, et consigné : les 362 fichiers qui renvoient à `specs/001`, à des ADR et à `research RS` seront rendus dans des projets qui n'ont pas ces pages. Recommandation de [ARCHI] : les remplacer par l'adresse publique de CELIAN dans une étape propre.

### Questions ouvertes pour le DSI

- `repository` obligatoire sous `gcp`, ou `root-sync.yaml` au projet seul (ce qui est fait) ? Obligatoire demande d'amender 20 exemples et les spécifications des tests.
- `renovate.json`, `Taskfile.yml`, `.betterleaks.toml` : au projet, au blueprint, ou scindés ?
- `security/scan-exceptions.yaml` au projet : le premier rendu embarque la liste vide du golden, donc aucune exception de CELIAN ne passe au projet. Confirmer que c'est voulu.
- `gcp/k8s/values/kustomization.yaml` : le garder entier au projet, ou séparer la liste des fichiers du texte du blueprint ?
- `x01` et le golden : le script est cité dans au moins dix fichiers du golden (relevé borné à dix) (`README.md`, `s17`, `s23`, `s26`, `s32`, `.gitignore`, `.markdownlint-cli2.yaml`, entre autres). Ces renvois devront disparaître d'un rendu.
