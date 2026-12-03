# ADR-022. Le catalogue passe en version 2 : valeur abstraite, type absent, composants, gouvernance individuelle, et un champ ouvert qui dit s'il bloque

| Champ | Valeur |
| --- | --- |
| Statut | accepté le 2026-12-03, à la GATE 3 |
| Date | 2026-12-01, mise à jour le 2026-12-03 (T042, puis T030 de la spec 003) |
| Auteur | [ARCHI], rédigé par [DEV] à l'étape 5a, complété par [ARCHI] le 2026-12-03 |
| Décideur | Lucas, à la GATE 3 du 2026-12-03 : il a validé le rapport et les propositions des seize questions (« je valide ! », `ROADMAP.md`), dont les questions 1, 4, 5 et 7, qui portent sur cet ADR |
| BENCH lié | aucun : le schéma prolonge le format de l'[ADR-009](ADR-009-catalogue.md), et la décision sur les champs ouverts (H14) se lit dans les principes, elle ne se mesure pas |
| Remplace | aucun. Modifie l'[ADR-009](ADR-009-catalogue.md) et prend acte, pour le catalogue, du changement que l'[ADR-021](ADR-021-spec-projet-v1.md) apporte à l'[ADR-013](ADR-013-fournisseur-identite.md) |

## Contexte et problème

L'[ADR-009](ADR-009-catalogue.md) fixe un fichier YAML par brique, validé par un JSON Schema, avec six mois entre deux vérifications. Les ADR-011, 012, 013, 014 et 015 ont chacun laissé à la phase 3 un besoin de format que la version 1 ne couvre pas : un composant que la cible fait tourner à côté de son service (le miroir de registres, ADR-011), une cible `gcp` où rien ne tourne (le serveur de mails de test, ADR-014), un mainteneur unique sans organisation (Mailpit, ADR-014), une brique que la spec déclare par une valeur abstraite (`postgres`, `redis`), des standards ouverts de plus (`jwt`, `openid-connect`, `smtp`).

Le plan de la phase 3 lisait « aucun blueprint ne peut encore s'en servir » comme un refus de toute option à champ ouvert. Le catalogue rend cette lecture intenable (hypothèse H14 de la spec 002) : le golden repo, qui utilise ces options, ne se générerait pas.

Cet ADR consigne le schéma tel que les étapes 4 et 5a l'ont livré (`schema/catalog-entry.schema.json`, version 2, tâches T030 à T038), la décision sur les champs ouverts et la relecture de ces champs du 2026-12-03 (T033).

## Options considérées

Pas de BENCH : le choix est une décision de lecture du principe IV et de forme de schéma. Deux lectures des champs ouverts ont été comparées dans la spec 002 (H14).

| Option | Verdict | Raison principale |
| --- | --- | --- |
| Tout champ ouvert bloque la résolution (lecture stricte du principe IV) | écartée | le golden repo, qui utilise des options à champs ouverts, ne se rend pas |
| Chaque champ ouvert dit s'il bloque (`blocking`), la résolution refuse seulement les bloquants | retenue | garde la traçabilité de chaque champ et laisse le blueprint avancer |
| Aucun champ ouvert ne bloque | écartée | un champ que rien ne ferme (le prix, le producteur d'un jeton) ne se signalerait plus |

## Décision

Le schéma d'entrée passe en version 2 (`schema_version: 2`). Une entrée en version 1 reste valide sans condition. Ce que la version 2 ajoute :

1. `abstract_value` : la valeur de la spec que l'entrée sert (`postgres`, `redis`, `gateway-api`, `kubernetes-secret`). Obligatoire quand `declared_by` vaut `spec`, refusé sinon. Le fichier porte le nom de la brique, la spec porte la valeur.
2. Le type de cible `absent`, permis sur `gcp` seulement et pour une brique `declared_by: target` seulement, avec `reason` et `readme_gap` obligatoires (ADR-014). La clé `gcp` reste obligatoire : `absent` dit qu'aucun service n'y tourne, et pourquoi.
3. `companions` sur une cible `oss` : les composants que la cible fait tourner avec son service, contrôlés comme l'entrée à leur propre chemin (ADR-011, avis retenu). Un attribut facultatif `profiles` dit quels profils en ont besoin.
4. Le modèle de gouvernance `individual` : une personne, sans organisation derrière le projet (Mailpit, compte personnel `axllent`). Un projet porté par une organisation sans fondation reste `community`.
5. Trois standards : `jwt` (RFC 7519), `openid-connect` (OpenID Connect Core 1.0) et `smtp` (RFC 5321), chacun avec sa source et sa date de lecture dans le tableau « Standards exposés » de `catalog/README.md`.
6. `blocking` et `blocking_reason` sur chaque champ ouvert (`pending`). `blocking: true`, valeur par défaut quand la clé manque, empêche la résolution de l'option. `blocking: false` demande `blocking_reason`, une ligne qui dit pourquoi le champ ne change rien à l'usage ; la clé est refusée avec `true` ou absente. La résolution refuse une option à champ bloquant (`[pending]`) et avertit pour les autres. Le contrôle du catalogue compte les deux.

### Règle du 2026-12-02 : un champ ouvert qui n'arrête pas le golden repo n'arrête pas la génération

Le DSI a tranché le 2026-12-02 les trois points ci-dessous, sur la preuve de l'étape 5b : avec les champs bloquants du 2026-12-01, la CLI refusait `[pending]` les cinq specs valides du dépôt (E5b-1), alors que le golden repo se rendait déjà avec ces trous. Lucas l'a confirmée le 2026-12-03 à la GATE 3 (questions 1 et 4).

1. Dix champs passent à `blocking: false`, avec une raison écrite dans l'entrée : `cache` sur `gcp` (`token-producer`, `auth-policy`, `psc-ports`), `identity` sur `local` (`quay-via-zot`, `chemin-interne-api`, `networkpolicy-kind`), `identity` sur `gcp` (`parcours-reel`, `ressources-opentofu`, `acces-noeuds-prives`) et `mirror-layout` du compagnon zot de `kubernetes-cluster`. Le catalogue n'a plus aucun champ bloquant : 36 champs non bloquants.
2. En échange, un champ ouvert ne disparaît pas. `celian validate` affiche une ligne par champ ouvert de l'option retenue : `warning: <brique> on <cible>: <champ> open, owner <porteur>`. Le code de sortie ne change pas. La résolution expose la même liste (`Resolution.open_fields`), que le README du projet généré reprend sous « À faire avant le premier apply » (T109), avec un porteur et une raison sans nom interne à CELIAN (D20).
3. Un champ bloquant sur un compagnon bloque seulement les combinaisons qui ont besoin de ce compagnon, pas la cible entière. Le compagnon porte un attribut facultatif `profiles` (`lite`, `standard`) : absent, toute combinaison qui fait tourner l'option a besoin du compagnon (le miroir de registres sert tous les profils, ADR-011) ; présent, seuls les profils listés sont refusés, les autres reçoivent l'avertissement. Un champ bloquant de l'option elle-même refuse toujours.

Le schéma ajoute donc `profiles` à `companion` (`schema/catalog-entry.schema.json`, tests dans `tests/catalog/test_schema_v2.py`).

### Relecture des champs ouverts du 2026-12-03 (T033)

[ARCHI] a relu les 36 champs le 2026-12-03, sur délégation du DSI, du point de vue de leur porteur et contre ce que le golden repo livre (`golden/saas-b2b/`). Aucun ne bloque la génération : les 36 restent `blocking: false`. Vingt raisons ont changé, dont une pour la seule date de validation. Les dix raisons écrites le 2026-12-02 disaient toutes la même chose (« le golden repo tourne avec ce champ ouvert ») ; elles nomment désormais le fichier ou le test du blueprint qui fonde le classement. Cinq étaient fausses. Les trois champs de `identity` sur `gcp` ne sont repris par aucun README, puisque aucune combinaison ne tire cette option (`offered: false`, `_deduced` de `cli/src/celian/resolve.py`). `configmanagement-api` prêtait à RS-16 un fait qu'elle ne contient pas. `nonroot-uid` disait que zot tourne en root si l'essai échoue, alors que l'essai a réussi.

La relecture a aussi trouvé huit champs que les tests du golden repo semblent avoir levés : `nonroot-uid` (E23, zot tourne sous l'UID 65532 depuis le 2026-11-26), `mirror-layout` (E10 en profil standard), `chemin-interne-api` (E29), `netpol-kind` de `cache` (E13), `netpol-kind` et `webroot-gateway` de `test-mail` (E31), `flux-controllers` (choix de T139, spec 001) et `gateway-class` (S07, E16). Leur fermeture revient à leur porteur, avec le test pour source (écart E5a-32 de la spec 002).

### Ce que l'ADR change aux ADR existants

Les ADR acceptés ne sont pas réécrits : cet ADR porte le changement, comme l'ADR-021 l'a fait pour les ADR-005, 007 et 013 (écart E3-7 de la spec 002).

- ADR-009, section « 1. Format du catalogue » : « Une cible qui a des `pending` est une entrée valide, qu'aucun blueprint ne peut encore utiliser » se lit désormais ainsi : seul un champ bloquant (`blocking: true`, ou sans `blocking`) empêche l'usage de l'option ; un champ non bloquant avertit et entre dans le README généré. La version du schéma vaut 1 ou 2. La clé `gcp` reste obligatoire, et le type `absent` y dit qu'aucun service ne tourne. Le message d'avertissement du contrôle compte les champs bloquants et non bloquants. La condition de révision sur la charge de relecture reçoit le résultat de T041 (section suivante).
- ADR-013 : l'ADR déclare la brique `identity` par la spec (`declared_by: spec`). L'ADR-021 (H7) la déduit de la cible `local` en profil `standard`, et la spec v1 n'a pas de clé `identity`. L'entrée `catalog/identity.yaml` porte donc `declared_by: target`, sans `abstract_value` (écart E5a-14). Conséquence : sur `gcp`, aucune combinaison ne tire `identity`, et Identity Platform reste décrite au catalogue, `not-covered` et `offered: false`.
- ADR-011 : `kubernetes-cluster.yaml` passe en version 2 pour porter le compagnon zot (écart E5a-21). La version 2 est gardée.
- ADR-014 : `test-mail` porte le type `absent` sur `gcp` et la gouvernance `individual` sur `local`.

## Résultat de T041 et condition de révision de l'ADR-009

[`catalog-review-load.md`](../../specs/002-blueprint-spec-cli/catalog-review-load.md) : au 2026-12-01, 9 entrées, 21 unités vérifiées, 68 sources, 13 contrôles de release, première échéance le 2027-05-19, deux relectures complètes par an en deux vagues de deux semaines. Le 2026-12-03, une relecture réelle de l'entrée `gateway` par un agent a pris 92,4 s pour 7 sources, soit 13,2 s par source ; la relecture humaine du diff n'est pas mesurée.

Constat du DSI du 2026-12-03 : la condition « la charge de relecture dépasse ce que l'équipe tient » n'est pas déclenchée. Lucas a validé à la GATE 3 que la conclusion attende une relecture chronométrée (question 7) ; le constat lui-même se confirme à la GATE 4.

## Points tranchés à la GATE 3

1. H14 : un champ ouvert dit s'il bloque, la résolution refuse les bloquants. Confirmé (question 1).
2. Les dix champs reclassés le 2026-12-02 et la lecture assouplie du principe IV : confirmés (question 1). Les raisons sont relues le 2026-12-03 (T033).
3. Un champ bloquant sur un compagnon ne bloque que les combinaisons qui en ont besoin, par l'attribut `profiles` : confirmé (question 4).
4. `auth-policy` du cache sur `gcp` se ferme avant un apply réel (question 5, R-48).
5. T041 : la condition de révision se conclut sur une relecture chronométrée (question 7).
6. `--no-verify` est interdit, parce qu'il saute aussi le scan de secrets ; seul `SKIP=<hook de test visé>` est permis pour un rouge local. Décision du DSI du 2026-12-02 (E5b-17), appliquée depuis.
7. L'identité suit l'ADR-021 : `declared_by: target`.
8. La version 1 du schéma reste ouverte à `absent`, `companions`, `individual` et `blocking` (E5a-5) : sans demande de Lucas, la version 1 reste valide sans condition.

## Questions ouvertes

Deux points ne figuraient pas dans les seize questions de la GATE 3. Ils reviennent à Lucas.

1. Gouvernance du chart `valkey` (E5a-13). Proposition [ARCHI] : garder `foundation`, `body: LF Projects`. Le chart est publié dans l'organisation `valkey-io` du projet Valkey, et `individual` désigne une personne sans organisation : la valeur ne s'applique pas. Que le dépôt `valkey-io/valkey-helm` suive la gouvernance du projet n'est pas vérifié : sa prochaine relecture le dit, et une valeur de plus ne s'ajoute que si elle montre l'inverse.
2. Les trois champs de `identity` sur `gcp` (`parcours-reel`, `ressources-opentofu`, `acces-noeuds-prives`) empêchent réellement l'usage d'Identity Platform : la couche OpenTofu n'a pas ses ressources. Proposition [ARCHI] : les repasser à `blocking: true`. Aucun rendu ne change, puisque l'option n'est jamais tirée ; le contrôle dirait alors « no blueprint may use this target yet » pour cette cible, ce qui est exact. Les tests qui listent les dix champs reclassés suivraient.

2026-12-03 : Lucas a tranché les deux points, sur les recherches du plan de la spec 003 (`ROADMAP.md`). Le chart `valkey` garde `foundation`, `body: LF Projects` (E5a-13). Les trois champs de `identity` sur `gcp` passent `blocking: true` (E5a-36), appliqué par T030 de la spec 003 : le schéma refusant `blocking_reason` sur un champ bloquant, chaque raison s'écrit en commentaire sous le champ. Aucune question ne reste ouverte.

## Conséquences

### Positives

- Le catalogue porte les neuf briques de la phase 3 : `cache`, `database`, `gateway`, `gitops`, `identity`, `kubernetes-cluster`, `secret-scanner`, `secrets`, `test-mail`. Le contrôle lit 9 entrées avec 0 erreur au 2026-12-02 (écart E5a-30).
- Chaque champ ouvert garde son porteur, dit s'il bloque et pourquoi : la lecture est vérifiable par machine, et la raison renvoie au fichier ou au test du blueprint.
- `--list-expiry` (T040) donne la liste triée des échéances.

### Négatives

- Une lecture moins stricte du principe IV : une option à champ non bloquant est utilisable. La relecture du 2026-12-03 a été faite par [ARCHI] sur délégation du DSI, pas par chaque porteur ; huit champs levés par le golden repo restent ouverts tant que leur porteur ne les ferme pas.
- Un champ non bloquant pour le rendu peut l'être pour un déploiement réel. Le cas le plus lourd est `token-producer` : sur GKE, l'API n'a aucun jeton du cache tant que le provider `google` n'a pas `google_memorystore_auth_token` (`gcp/tofu/cache_secret.tf`).
- Le schéma v2 n'interdit pas à une entrée en version 1 d'employer `absent`, `companions`, `individual` ou `blocking` (E5a-5). Seul `abstract_value` suit la version.
- Les échéances se concentrent en deux fenêtres de deux semaines par an (T041).

### Effet sur les cibles hors MVP

Aucun. `local` et `gcp` restent les deux seules clés de `targets` ; une cible hors MVP ajoute une clé, et `absent` vaut pour elle comme pour `gcp` si son schéma le permet.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | schéma, contrôle et sortie `--list-expiry` ont des tests (`tests/catalog/`) ; les entrées de données passent `catalog-check` |
| II. Spec abstraite, catalogue concret | respecté | `abstract_value` porte la valeur de la spec, le nom du service vit au catalogue |
| III. L'entretien choisit le mode d'hébergement, open source ailleurs | respecté | `local` n'accepte que `oss` ; `gcp` liste ses options, managée ou auto-hébergée, chacune avec `choose_when`, `validation` et `offered` ; `absent` dit qu'aucun service ne tourne |
| IV. Catalogue traçable | lecture assouplie, validée par Lucas le 2026-12-03 | licence, gouvernance, statut, date et source restent obligatoires ; un champ ouvert n'en fait pas partie, il garde son porteur et sa raison, et `celian validate` l'affiche en avertissement |
| V. Gouvernance ouverte d'abord | respecté | `individual` rend visible un projet à mainteneur unique au lieu de le ranger en `community` |
| VI. Récent mais éprouvé | respecté | aucune entrée ne touche un critère éliminatoire au 2026-12-01 |
| VII. Une commande pour démarrer | sans objet | pas de changement du démarrage |
| VIII. Aucun fait de mémoire | respecté | chaque entrée porte ses sources datées ; chaque raison relue le 2026-12-03 cite le fichier ou le test du golden repo qui la fonde |
| IX. Aucun secret dans le dépôt | sans objet | aucune valeur secrète au catalogue |
| X. Aucune dépense cloud sans accord | respecté | aucune action cloud |

### Dérogations

Aucune.

## Condition de révision

La décision se rouvre si l'un de ces faits se vérifie :

- Lucas revient sur la lecture du principe IV : tout champ ouvert bloque de nouveau ;
- le temps mesuré d'une relecture réelle dépasse ce que l'équipe tient, constat à confirmer à la GATE 4 ;
- une cible hors MVP est ouverte : le schéma reçoit sa clé ;
- un champ non bloquant s'avère bloquer une génération réelle : il se reclasse, et la règle se resserre.

## Sources

Aucun fait technique externe nouveau n'entre dans cet ADR : les faits des entrées sont dans `catalog/*.yaml`, chacun avec son URL et sa date de lecture. Les sources ci-dessous sont des fichiers du dépôt.

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| `schema/catalog-entry.schema.json` | 2026-12-03 | Version 2 : `abstract_value`, `absent`, `companions` et `profiles`, `individual`, `blocking`, `blocking_reason` (une ligne de 200 caractères au plus) |
| `catalog/README.md`, « Standards exposés » | 2026-12-03 | RFC 7519, OpenID Connect Core 1.0 et RFC 5321, chacune lue le 2026-12-01 |
| `specs/002-blueprint-spec-cli/spec.md`, H14 | 2026-12-01 | Recommandation retenue sur les champs ouverts |
| `specs/002-blueprint-spec-cli/tasks.md`, E5a-24, E5a-27, E5b-1 à E5b-3, E5b-12, E5b-14, E5b-17 | 2026-12-03 | Constat de l'étape 5b et règle du 2026-12-02 |
| `ROADMAP.md`, « GATE 3, passée le 03/12/2026 » et « Questions pour la GATE 3 » | 2026-12-03 | Validation de Lucas, questions 1, 4, 5 et 7 |
| `ROADMAP.md`, « Décisions de Lucas du 03/12/2026, sur les recherches du plan » | 2026-12-03 | E5a-36 (`blocking: true` pour trois champs de `identity` sur `gcp`) et E5a-13 (`foundation` gardé) |
| `specs/002-blueprint-spec-cli/catalog-review-load.md` | 2026-12-03 | Résultat de T041, temps mesuré sur `gateway`, constat du DSI |
| [ADR-009](ADR-009-catalogue.md), section « 1. Format du catalogue » ; [ADR-013](ADR-013-fournisseur-identite.md), « Entrée au catalogue » ; [ADR-021](ADR-021-spec-projet-v1.md), « Décision » | 2026-12-03 | Phrase sur les `pending` que cet ADR change ; `declared_by: spec` de l'ADR-013 ; `identity` déduite de la cible (H7) |
| `cli/src/celian/resolve.py`, `_deduced` | 2026-12-03 | `identity` et `test-mail` tirées par `local` en profil `standard` seulement |
| `golden/saas-b2b/` : `gcp/tofu/apis.tf`, `cache.tf`, `cache_secret.tf`, `cluster.tf`, `config_sync.tf`, `secrets.tf`, `gcp/README.md` (« Projet existant »), `gcp/policy/tofu_memorystore.rego`, `local/flux/kustomization.yaml`, `local/mirror/`, `local/scripts/mirror.sh`, `local/scripts/lib/local-env.sh`, `local/identity/`, `local/tests/` (E10, E13, E23, E29, E31) | 2026-12-03 | Ce que le blueprint livre pour chacun des 36 champs ouverts (T033) |
