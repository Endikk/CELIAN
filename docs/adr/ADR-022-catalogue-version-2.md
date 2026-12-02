# ADR-022. Le catalogue passe en version 2 : valeur abstraite, type absent, composants, gouvernance individuelle, et un champ ouvert qui dit s'il bloque

| Champ | Valeur |
| --- | --- |
| Statut | proposé, à valider par Lucas |
| Date | 2026-12-01 |
| Auteur | [ARCHI], rédigé par [DEV] à l'étape 5a |
| Décideur | Lucas, en attente |
| BENCH lié | aucun : le schéma prolonge le format de l'[ADR-009](ADR-009-catalogue.md), et la décision sur les champs ouverts (H14) se lit dans les principes, elle ne se mesure pas |
| Remplace | aucun |

## Contexte et problème

L'[ADR-009](ADR-009-catalogue.md) fixe un fichier YAML par brique, validé par un JSON Schema, avec six mois entre deux vérifications. Les ADR-011, 012, 013, 014 et 015 ont chacun laissé à la phase 3 un besoin de format que la version 1 ne couvre pas : un composant que la cible fait tourner à côté de son service (le miroir de registres, ADR-011), une cible `gcp` où rien ne tourne (le serveur de mails de test, ADR-014), un mainteneur unique sans organisation (Mailpit, ADR-014), une brique que la spec déclare par une valeur abstraite (`postgres`, `redis`), des standards ouverts de plus (`jwt`, `openid-connect`, `smtp`).

Le plan de la phase 3 lisait « aucun blueprint ne peut encore s'en servir » comme un refus de toute option à champ ouvert. Le catalogue d'aujourd'hui rend cette lecture intenable (hypothèse H14 de la spec 002) : le golden repo, qui utilise ces options, ne se générerait pas.

Cet ADR consigne le schéma tel que les étapes 4 et 5a l'ont livré (`schema/catalog-entry.schema.json`, version 2, tâches T030 à T038) et la décision sur les champs ouverts, que Lucas doit confirmer.

## Options considérées

Pas de BENCH : le choix est une décision de lecture du principe IV et de forme de schéma. Deux lectures des champs ouverts ont été comparées dans la spec 002 (H14).

| Option | Verdict | Raison principale |
| --- | --- | --- |
| Tout champ ouvert bloque la résolution (lecture stricte du principe IV) | écartée | le golden repo, qui utilise des options à champs ouverts, ne se rend pas |
| Chaque champ ouvert dit s'il bloque (`blocking`), la résolution refuse seulement les bloquants | retenue | garde la traçabilité de chaque champ et laisse le blueprint avancer |
| Aucun champ ouvert ne bloque | écartée | un champ que rien ne ferme (le prix, le producteur d'un jeton) ne se signalerait plus |

## Décision

Le schéma d'entrée passe en version 2. Une entrée en version 1 reste valide sans condition. Ce que la version 2 ajoute :

1. `abstract_value` : la valeur de la spec que l'entrée sert (`postgres`, `redis`, `gateway-api`, `kubernetes-secret`). Obligatoire quand `declared_by` vaut `spec`, refusé sinon. Le fichier porte le nom de la brique, la spec porte la valeur.
2. Le type de cible `absent`, permis sur `gcp` seulement et pour une brique `declared_by: target` seulement, avec `reason` et `readme_gap` obligatoires (ADR-014).
3. `companions` sur une cible `oss` : les composants que la cible fait tourner avec son service, contrôlés comme l'entrée à leur propre chemin (ADR-011, avis retenu). Un attribut facultatif `profiles` dit quels profils en ont besoin.
4. Le modèle de gouvernance `individual` : une personne sans organisation derrière le projet.
5. Trois standards : `jwt`, `openid-connect`, `smtp`, chacun avec sa source dans `catalog/README.md`.
6. `blocking` et `blocking_reason` sur chaque champ ouvert (`pending`). `blocking: true`, valeur par défaut quand la clé manque, empêche la résolution de l'option. `blocking: false` demande `blocking_reason`, une ligne qui dit pourquoi le champ ne change rien à l'usage ; la clé est refusée avec `true` ou absente. La résolution refuse une option à champ bloquant (`[pending]`) et avertit pour les autres. Le contrôle du catalogue compte les deux.

### Règle du 2026-12-02 : un champ ouvert qui n'arrête pas le golden repo n'arrête pas la génération

Le DSI a tranché le 2026-12-02 les points 2 et 3 ci-dessous, sur la preuve de l'étape 5b : avec les champs bloquants du 2026-12-01, la CLI refusait `[pending]` les cinq specs valides du dépôt (E5b-1), alors que le golden repo tourne déjà avec ces trous. La décision attend la confirmation de Lucas.

1. Dix champs passent à `blocking: false`, avec une raison écrite dans l'entrée : `cache` sur `gcp` (`token-producer`, `auth-policy`, `psc-ports`), `identity` sur `local` (`quay-via-zot`, `chemin-interne-api`, `networkpolicy-kind`), `identity` sur `gcp` (`parcours-reel`, `ressources-opentofu`, `acces-noeuds-prives`) et `mirror-layout` du compagnon zot de `kubernetes-cluster`. Le catalogue n'a plus aucun champ bloquant : 36 champs non bloquants.
2. En échange, un champ ouvert ne disparaît pas. `celian validate` affiche une ligne par champ ouvert de l'option retenue : `warning: <brique> on <cible>: <champ> open, owner <porteur>`. Le code de sortie ne change pas. La résolution expose la même liste (`Resolution.open_fields`), que le README du projet généré reprendra sous « à faire avant le premier apply » (tâche de l'étape 7 ou 8).
3. Un champ bloquant sur un compagnon bloque seulement les combinaisons qui ont besoin de ce compagnon, pas la cible entière. Le compagnon porte un attribut facultatif `profiles` (`lite`, `standard`) : absent, toute combinaison qui fait tourner l'option a besoin du compagnon (le miroir de registres sert tous les profils, ADR-011) ; présent, seuls les profils listés sont refusés, les autres reçoivent l'avertissement. Un champ bloquant de l'option elle-même refuse toujours.

Le schéma ajoute donc `profiles` à `companion` (`schema/catalog-entry.schema.json`, tests dans `tests/catalog/test_schema_v2.py`).

### Ce que l'ADR change aux ADR existants

- ADR-009 : la version du schéma vaut 1 ou 2. Le message d'avertissement `[pending]` compte les champs bloquants et non bloquants. La condition de révision sur la charge de relecture reste ouverte (voir plus bas).
- ADR-013 : l'identité est déclarée par la cible, `declared_by: target` (tâche T036). L'ADR-013 écrit `declared_by: spec`. L'entrée `identity` suit la tâche. Si Lucas retient l'ADR-013 telle quelle, `identity` repasse en `declared_by: spec` avec `abstract_value`, et la spec doit alors la déclarer.
- ADR-011 : `kubernetes-cluster.yaml` passe en version 2 pour porter `companions` (écart E5a-21).

## Conséquences

### Positives

- Le catalogue porte les neuf briques de la phase 3 : `cache`, `database`, `gateway`, `gitops`, `identity`, `kubernetes-cluster`, `secret-scanner`, `secrets`, `test-mail`. Le contrôle lit 9 entrées avec 0 erreur au 2026-12-01.
- Chaque champ ouvert garde son porteur et dit s'il bloque : la lecture est vérifiable par machine.
- `--list-expiry` (T040) donne la liste triée des échéances.

### Négatives

- Une lecture moins stricte du principe IV : une option à champ non bloquant est utilisable. Les 36 champs non bloquants portent une raison écrite, mais aucun porteur ne les a tous relus (E5a-3, E5a-19, E5a-26). Les dix reclassés le 2026-12-02 l'ont été par décision du DSI, sans relecture de leur porteur.
- Le schéma v2 n'interdit pas à une entrée en version 1 d'employer `absent`, `companions`, `individual` ou `blocking` (E5a-5). Seul `abstract_value` suit la version.
- Les échéances se concentrent en deux fenêtres de deux semaines par an (T041, [`catalog-review-load.md`](../../specs/002-blueprint-spec-cli/catalog-review-load.md)).

### Effet sur les cibles hors MVP

Aucun. `local` et `gcp` restent les deux seules clés de `targets` ; une cible hors MVP ajoute une clé.

## Résultat de T041 et condition de révision de l'ADR-009

[`catalog-review-load.md`](../../specs/002-blueprint-spec-cli/catalog-review-load.md), mesuré le 2026-12-01 : 9 entrées, 21 unités vérifiées, 68 sources, 13 contrôles de release, première échéance le 2027-05-19. Deux relectures complètes par an. Le temps d'une relecture n'est pas mesuré : la condition « la charge de relecture dépasse ce que l'équipe tient » reste ouverte, et [ARCHI] la tranche après la première relecture réelle.

## Points que Lucas doit trancher

1. Confirmer H14 : un champ ouvert dit s'il bloque, la résolution refuse les bloquants.
2. Un blocage sur un composant bloque-t-il toute la cible ? Tranché par le DSI le 2026-12-02 (règle ci-dessus, attribut `profiles`), à confirmer. Le contrôle affichait aujourd'hui « no blueprint may use this target yet » pour toute la cible `local` de `kubernetes-cluster`, à cause du seul champ `mirror-layout` de zot (E5a-24). Trancher : le blocage touche la cible, ou seulement le composant.
3. Les champs bloquants que le golden repo semble avoir levés. Tranché par le DSI le 2026-12-02 : les dix champs passent à `blocking: false`, à confirmer. `identity` porte trois champs bloquants sur `local` (`quay-via-zot`, `chemin-interne-api`, `networkpolicy-kind`) et trois sur `gcp` ; `cache` en porte trois sur `gcp`. Le golden repo utilise Keycloak et zot sur `local`. Avec la règle de refus, la cible `local` ne se résoudrait pas pour `identity` ni pour `kubernetes-cluster`, ce que le critère SC-008 (« 0 champ ouvert bloquant sur une option que le golden repo utilise ») interdit. Chaque champ se ferme avec sa source ou se reclasse après relecture par son porteur.
4. Le modèle de gouvernance d'un chart maintenu par un projet de fondation (E5a-13) : `foundation` pour le chart `valkey`, ou une valeur de plus.
5. L'identité : `declared_by: target` (tâche) ou `spec` (ADR-013).
6. Un commit rouge fait avec `--no-verify` parce que le hook refuse un test rouge (E5a-22). Décision du DSI du 2026-12-02, à confirmer : `--no-verify` est interdit, parce qu'il saute aussi le scan de secrets ; seul `SKIP=<hook de test visé>` est permis pour un rouge local.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | schéma, contrôle et sortie `--list-expiry` ont des tests (`tests/catalog/`) ; les entrées de données passent `catalog-check` |
| II. Spec abstraite, catalogue concret | respecté | `abstract_value` porte la valeur de la spec, le nom du service vit au catalogue |
| III. Managé sur le cloud, open source ailleurs | respecté | `local` n'accepte que `oss`, `gcp` liste managé et auto-hébergé, `absent` dit qu'aucun service ne tourne |
| IV. Catalogue traçable | lecture assouplie, à confirmer | un champ non bloquant n'empêche plus l'usage ; chaque champ garde son porteur et sa raison, et `celian validate` l'affiche en avertissement |
| V. Gouvernance ouverte d'abord | respecté | `individual` rend visible un projet à mainteneur unique au lieu de le ranger en `community` |
| VI. Récent mais éprouvé | respecté | aucune entrée ne touche un critère éliminatoire au 2026-12-01 |
| VII. Une commande pour démarrer | sans objet | pas de changement du démarrage |
| VIII. Aucun fait de mémoire | respecté | chaque entrée porte ses sources lues le 2026-12-01 ; deux faits non sourcés ont été retirés ou datés à la relecture (voir les écarts du fichier de tâches) |
| IX. Aucun secret dans le dépôt | sans objet | aucune valeur secrète au catalogue |
| X. Aucune dépense cloud sans accord | respecté | aucune action cloud |

### Dérogations

Aucune.

## Condition de révision

La décision se rouvre si l'un de ces faits se vérifie :

- Lucas refuse la lecture assouplie du principe IV : tout champ ouvert bloque de nouveau ;
- le temps mesuré d'une relecture réelle dépasse ce que l'équipe tient ;
- une cible hors MVP est ouverte : le schéma reçoit sa clé ;
- un champ non bloquant s'avère bloquer une génération réelle : il se reclasse, et la règle se resserre.

## Sources

Aucun fait technique nouveau n'entre dans cet ADR : les faits des entrées sont dans `catalog/*.yaml`, chacun avec son URL et sa date de lecture.

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| `schema/catalog-entry.schema.json` (dépôt) | 2026-12-01 | Version 2 : `abstract_value`, `absent`, `companions`, `individual`, `blocking`, `blocking_reason` |
| `catalog/README.md` (dépôt) | 2026-12-01 | Règles de l'entrée, des champs ouverts, du type `absent` et des standards |
| `scripts/catalog/check_catalog.py --list-expiry`, via `pre-commit` | 2026-12-01 | 68 sources, 21 vérifications, 13 contrôles de release, première échéance le 2027-05-19 |
| `specs/002-blueprint-spec-cli/spec.md`, H14 (dépôt) | 2026-12-01 | Recommandation retenue sur les champs ouverts |
| `specs/002-blueprint-spec-cli/tasks.md`, E5a-24, E5a-27, E5b-1 à E5b-3 (dépôt) | 2026-12-02 | Constat de l'étape 5b : la CLI refusait les cinq specs du dépôt, d'où la règle du 2026-12-02 |
