# Contrat : la spec projet v1

Ce contrat fixe ce que `schema/spec.schema.json` doit exprimer (ADR-001, FR-001 à FR-006). Le schéma l'applique, les exemples le montrent, les tests le prouvent. Il peut s'amender jusqu'à la GATE 3 : rien n'est publié avant, et l'inventaire du golden repo (tâche T053) complète la liste des champs de projet. Après la gate, tout changement passe par une version du schéma.

## Forme

```yaml
# Exemple valide, la spec du golden repo (schema/examples/valid/golden.yaml).
schema_version: 1
project:
  name: saas-b2b
  description: Projet de référence du blueprint SaaS B2B de CELIAN.
  owners: ["@Endikk"]
  repository: celian-owners/saas-b2b
targets: [local, gcp]
profile: standard
gcp:
  project_id: celian-golden-example
  region: europe-west9
load: small
components:
  database: postgres
  cache: redis
  gateway: gateway-api
  secrets: kubernetes-secret
hosting:
  database:
    mode: managed
    reason: Seule option couverte par la matrice, aucune équipe pour exploiter une base.
  cache:
    mode: managed
    reason: Seule option couverte par la matrice, même moteur que sur le PC.
  gateway:
    mode: managed
    reason: Seule option couverte par la matrice, le contrôleur du cluster.
  secrets:
    mode: managed
    reason: Seule option couverte par la matrice, la synchronisation du cluster.
```

Les valeurs ci-dessus sont des exemples. Les identifiants `project_id` et le dépôt sont fictifs, et le propriétaire de l'exemple du golden est celui du golden repo (`@Endikk`), pour que son rendu égale `CODEOWNERS` (E8-22). Le domaine `example` n'existe pas, et aucun secret n'entre dans la spec (US-012). Les raisons de l'exemple disent « seule option couverte » parce que le catalogue n'offre qu'elle (H2).

## Champs

| Chemin | Obligatoire | Contenu | Règle |
| --- | --- | --- | --- |
| `schema_version` | oui | `1` | constante ; une version inconnue est refusée avec un message qui la nomme |
| `project.name` | oui | nom du projet, devient le nom du dépôt, des espaces de noms et des préfixes | `^[a-z][a-z0-9-]{1,38}[a-z0-9]$`, 3 à 40 caractères ; aucun `..`, aucune barre ; 4 à 20 caractères si `gcp` ∈ `targets` (borne de `name` dans `gcp/tofu/variables.tf`, D2 du 2026-12-02) |
| `project.description` | oui | une ligne | 1 à 200 caractères, sans saut de ligne |
| `project.owners` | oui | propriétaires du code, pour `CODEOWNERS` | 1 à 10 éléments uniques, de 100 caractères au plus ; `@compte` ou `@organisation/equipe` : `^@(?=[^/]{1,39}(?:/\|$))[A-Za-z0-9]+(-[A-Za-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)?$`, avec 39 caractères au plus pour le nom du compte ou de l'organisation ; l'adresse e-mail est refusée (RS-15) |
| `project.repository` | si `gcp` ∈ `targets` | dépôt GitHub du projet, `propriétaire/nom` ; Config Sync le lit sur `gcp`, et le golden repo l'écrit `OWNER/REPO` (`gcp/k8s/bootstrap/root-sync.yaml`) | 3 à 140 caractères ; propriétaire de 39 caractères au plus, sans tirets consécutifs (règle d'un compte, RS-15) ; nom de 1 à 100 caractères parmi lettres, chiffres, point, tiret et tiret bas, ni `.` ni `..` : restriction qu'aucune source n'écrit, un nom rare mais valide peut être refusé à tort, jamais l'inverse ; l'adresse complète, `git@` et `.git` sont refusés ; facultatif sans `gcp` (D1 du 2026-12-02 : `gcp/k8s/bootstrap/root-sync.yaml` est rendu entièrement depuis la spec) |
| `targets` | oui | cibles du projet | sous-ensemble non vide et sans doublon de `local`, `gcp` ; toute autre valeur est refusée avec la raison « outside the MVP matrix » |
| `profile` | si `local` ∈ `targets` | `lite` ou `standard` | interdit sinon (H8) |
| `gcp.project_id` | si `gcp` ∈ `targets` | identifiant du projet GCP | `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` (6 à 30 caractères), sans `google` ni `ssl` (RS-15) ; interdit sans `gcp` |
| `gcp.region` | si `gcp` ∈ `targets` | région | `^[a-z]+-[a-z]+[0-9]{1,2}$`, 30 caractères au plus, déduit du tableau des régions et non écrit par la source (RS-15) ; interdit sans `gcp` |
| `load` | non, permis seulement si `gcp` ∈ `targets` | charge attendue : `small`, `medium` ou `large` ; absent, il vaut `small` | énumération fermée, interdit sans `gcp` (décision de Lucas du 2026-12-09). Elle dimensionne la couche `gcp` : disponibilité de Cloud SQL, réplicas, PodDisruptionBudget, répartition entre zones ; la cible locale garde un réplica quoi qu'il arrive |
| `components.database` | oui | `postgres` | énumération fermée ; le catalogue en tire l'entrée `database` |
| `components.cache` | oui | `redis` | énumération fermée (condition 2 de l'ADR-001) ; l'entrée `cache` la sert par Valkey |
| `components.gateway` | oui | `gateway-api` | énumération fermée |
| `components.secrets` | oui | `kubernetes-secret` | énumération fermée |
| `hosting.<brique>.mode` | si `gcp` ∈ `targets` | `managed` ou `self-hosted` | une entrée par brique de `components`, ni plus ni moins ; interdit sans `gcp` |
| `hosting.<brique>.reason` | avec `mode` | la raison en une phrase | 1 à 200 caractères, une ligne, sans saut de ligne final |

Toute clé inconnue est refusée (`additionalProperties: false` à chaque niveau). Aucun champ ne reçoit un secret, un jeton, un mot de passe ou une clé (ADR-001, condition 4).

## Briques déclarées et briques déduites (H7)

La spec déclare quatre briques. Le blueprint en tire d'autres de la cible et du profil :

| Brique | Déclarée par | Quand le blueprint la rend |
| --- | --- | --- |
| `database`, `cache`, `gateway`, `secrets` | la spec | toujours, sur chaque cible visée |
| `kubernetes-cluster` | la cible | toujours |
| `gitops` | la cible | `local` en `standard` ; `gcp` toujours (Config Sync) |
| `identity` | la cible | `local` en `standard` seulement : sa ligne `gcp` garde des champs ouverts, aucune couche `gcp` n'en construit |
| `test-mail` | la cible | `local` en `standard` seulement : rien sur `gcp` (ADR-014) |
| miroir de registres | composant de `kubernetes-cluster` sur `local` | toujours sur `local` (ADR-011) |

Une brique déduite n'a ni champ de spec ni mode : sa ligne `gcp`, quand elle en a, est celle que le catalogue décrit.

## Règles que le schéma seul n'exprime pas

La CLI les applique après le schéma, dans la même passe de rapport.

| Règle | Source |
| --- | --- |
| aucun nom de service du catalogue comme valeur d'un champ de brique ni comme clé (H9) | US-003, principe II |
| `hosting` désigne exactement les briques de `components` | US-013 |
| un `mode` sans option couverte et proposée au catalogue est refusé à la résolution, pas au schéma : le schéma ne lit pas le catalogue | principe I, R-43 |
| la raison ne finit pas par un saut de ligne, même si le motif du schéma le laisse passer (RS-06) | ADR-009 |
| fichier de 64 Kio au plus, UTF-8, sans alias, sans clé de fusion, sans clé en double | ADR-001, condition 1 |

Borne de lecture : 65 536 octets (64 Kio), fixée à la tâche T028 le 2026-12-02. Mesure : le plus gros des 29 exemples du dépôt est `golden.yaml`, 976 octets (`wc -c`). Estimation, non mesurée sur un fichier : en additionnant les bornes du schéma (dix propriétaires de 100 caractères, une description et quatre raisons de 200 caractères, les clés), un fichier sans commentaire reste sous 4 Kio. La borne laisse donc une marge de 16 contre 1 au pire cas du schéma. Un fichier plus gros est refusé avant l'analyse, par la règle `file-size`.

## Messages d'erreur

Chaque erreur tient sur une ligne : `error: <fichier>: <chemin JSON>: [<règle>] <raison>`, comme le contrôle du catalogue. Toutes les erreurs sortent en une passe, triées par chemin. Exemple : `error: spec.yaml: /targets/1: [enum] 'aws' is not an MVP target: only local and gcp are covered`.

## Exemples du dépôt

Rangés dans `schema/examples/`. Chaque fichier invalide commence par des commentaires `# expect: <chemin> <mot-clé>`, un par erreur attendue (la racine est `/`, le mot-clé est celui de python-jsonschema) ; le test compare la liste triée, sans rien en plus. Cas minimaux à couvrir : cible hors matrice, version absente, version inconnue, clé inconnue, nom de projet hors motif, nom de projet de trop de caractères, `..` dans le nom, `gcp` sans projet, `gcp` sans région, `local` sans profil, profil sans `local`, `hosting` sans `gcp`, `gcp` sans `hosting`, mode inconnu, raison vide, raison sur deux lignes, raison qui finit par un saut de ligne, service du catalogue comme valeur de brique, brique manquante dans `hosting`, une spec à trois erreurs, alias YAML, clé en double.

Étape 3 : les cas que le schéma refuse seul sont rangés (23 fichiers invalides, 6 valides). L'alias YAML, la clé en double et la raison qui finit par un saut de ligne n'y sont pas, parce que le schéma ne les refuse pas : ils arrivent avec le chargeur strict et `celian validate` (écart E3-1). Les interdictions conditionnelles s'écrivent `not: {}` pour que l'erreur porte le chemin du champ (écart E3-4).

Étape 6 (T053) : l'inventaire du golden repo ([golden-inventory.md](../golden-inventory.md)) ajoute un seul champ de projet, `project.repository`, facultatif. Aucun autre n'est nécessaire : le nom d'hôte local est `localhost`, les identifiants GCP viennent de `gcp`, les valeurs de `platform.yaml` sont des constantes du blueprint. Deux décisions du DSI du 2026-12-02 (étape 8) amendent ces champs : `project.repository` devient obligatoire sous `gcp` (D1), et `project.name` se borne à 4 à 20 caractères sous `gcp`, comme `gcp/tofu/variables.tf` (D2, écart E6-3 levé). Les exemples avec `gcp` portent un dépôt, et trois exemples invalides les montrent (`gcp-without-repository`, `gcp-name-too-short`, `gcp-name-too-long`).
