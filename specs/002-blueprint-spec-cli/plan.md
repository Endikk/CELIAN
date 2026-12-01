# Implementation Plan: blueprint SaaS B2B, spec projet v1 et CLI

**Branch**: `docs/spec-blueprint-saas-b2b` (fonctionnalité `002-blueprint-spec-cli`) | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: spécification `specs/002-blueprint-spec-cli/spec.md` (20 exigences, 10 critères de succès, 7 récits, 15 hypothèses) et sa liste de contrôle [checklists/requirements.md](checklists/requirements.md). Plan court de la phase 3 du DSI, validé par délégation le 2026-12-01.

**Auteur** : [ARCHI] pour la conception, [DEV] pour l'outillage, à la demande du DSI. Relecture du DSI avant la première PR.

## Summary

La phase 3 tire du golden repo un blueprint Copier unique, fixe le schéma de la spec projet, et écrit la CLI qui relie les deux. Une spec YAML abstraite se valide contre un JSON Schema 2020-12. La CLI la résout contre le catalogue, complété des briques base, cache, identité, courrier de test et miroir, puis appelle Copier sur le blueprint. Le rendu est un dépôt complet, avec la spec copiée dedans et son architecture dessinée en C4, en Mermaid. Le golden repo devient le rendu de la spec d'exemple, comparé par la CI.

Le chemin critique est : essais de Copier, inventaire du golden repo, `generate`, blueprint par couches, golden devenu rendu. Le récit 1 (valider) et le catalogue se livrent avant, en parallèle, et tiennent seuls.

Les choix de technos viennent des ADR-001 à 003 et 009, que ce plan ne rouvre pas. Il fixe ce que ces ADR laissaient à la phase 3 : la forme du schéma de spec, la disposition du blueprint, le lien entre spec et catalogue, le contenu de la CLI et la découpe en PR. Trois ADR sont à écrire (019 à 021, numéros proposés) et un quatrième pour la CI du projet généré (022).

Documents de conception : [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md).

## Technical Context

Aucune version n'est écrite de mémoire. Chacune renvoie à un ADR, à un point de [research.md](research.md) ou à une tâche de vérification. Lectures du 2026-12-01 sauf mention.

**Language/Version** : Python, version minimale 3.12 proposée par l'ADR-003 (condition 2), à confirmer par la tâche T001. Mermaid pour les diagrammes, bash pour les scripts (compatible avec le bash 3.2 de macOS, sans heredoc, comme le golden repo).

**Primary Dependencies** :

| Brique | Version et référence | Source |
| --- | --- | --- |
| Copier | 9.19.1, du 2026-10-13, licence MIT ; plancher 9.19.0, plafond `<10` | `gh api repos/copier-org/copier/releases/latest` ; ADR-002, conditions 1 et 2 |
| Jinja2 | plancher 3.1.6, du 2025-03-05 | `gh api repos/pallets/jinja/releases/latest` ; ADR-002, condition 1 |
| PyYAML | 5.4 au moins ; dernière étiquette GitHub 6.0.4, du 2026-11-20, publication sur PyPI à vérifier (T002) | ADR-001, condition 1 ; `gh api repos/yaml/pyyaml/releases` |
| python-jsonschema | 4.26.0, du 2026-01-07, licence MIT, 2020-12 complet ; revérification le 2027-01-07 (R-24) | `gh api repos/python-jsonschema/jsonschema/releases/latest` ; ADR-001 |
| pytest | exact, dans le hook, comme `catalog-check-tests` | `.pre-commit-config.yaml` |
| Mermaid | C4 décrit par la documentation ; version de GitHub inconnue | RS-08 ; H10 |

**Storage** : aucun. Fichiers YAML et dossiers temporaires.

**Testing** : pytest pour la CLI, le schéma, le catalogue et le blueprint ; les essais de Copier sont des tests ; lancés par `pre-commit` (hooks `cli-tests`, `spec-check`, existants `catalog-check-tests`) et par la CI, jamais à la main. Comparaison d'arbres pour les rendus. Les tests du golden repo (`tests/run-static.sh`, conftest, shellcheck) tournent sur les rendus.

**Target Platform** : poste macOS ou Linux de Lucas et runners `ubuntu-latest` de GitHub. Windows hors périmètre (Q5).

**Project Type** : outil en ligne de commande avec un modèle de génération et ses schémas, dans le dépôt du générateur.

**Performance Goals** : mesurer, ne pas promettre. Départ : génération complète sous 60 s (H13, SC-009), à corriger par la tâche T104. ADR-002 a mesuré 0,48 s sur un gabarit de quatre fichiers ; le golden repo en compte 718.

**Constraints** : aucune confiance accordée à Copier, aucun `_tasks`, `_migrations` ni `_jinja_extensions` ; la CLI ne lance ni `tofu`, ni `gcloud`, ni `kubectl`, ni `docker` ; aucun secret ; entrée non fiable pour la spec ; mêmes sorties pour mêmes entrées.

**Scale/Scope** : un blueprint, deux cibles, deux profils, cinq combinaisons, quatre briques déclarées, huit briques en tout, 718 fichiers de golden repo à classer.

Aucun marqueur NEEDS CLARIFICATION ne reste : les points ouverts sont des hypothèses datées (spec, H1 à H13) ou des points non vérifiés avec leur porteur (research, dernière section).

## Constitution Check

Constitution 2.0.0 relue le 2026-12-01.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | Chaque tâche de code suit sa tâche de test en rouge ; les cinq combinaisons sont rendues et testées avant d'être proposées ; la CLI refuse une combinaison hors tableau ; la matrice complète arrive en phase 4 |
| II. Spec abstraite, catalogue concret | respecté | Valeurs de brique fermées par énumération, noms de service refusés par un test qui lit le catalogue, noms de service du C4 pris au catalogue, couche de cible seule à nommer un service |
| III. Hébergement choisi, open source ailleurs | respecté | `hosting` porté par la spec, mode et raison par brique ; une option non couverte n'est jamais proposée ; rien de managé sur `local` |
| IV. Catalogue traçable | respecté | Cinq entrées au format de l'ADR-009 avec sources lues le jour de la tâche ; la résolution refuse une option dont un champ ouvert est bloquant (H14, lecture à confirmer par Lucas) |
| V. Gouvernance ouverte d'abord | respecté | Valkey, Keycloak, zot, CloudNativePG relevés avec leur gouvernance ; Mailpit, porté par une personne seule, entre avec le champ `individual` qui le dit ; Copier et python-jsonschema sont des outils du générateur déjà jugés (ADR-001, ADR-002) |
| VI. Récent mais éprouvé | respecté | Chaque version de dépendance se vérifie à 7 jours au moins (T002) ; Renovate suit la règle (T008) |
| VII. Une commande pour démarrer | sans objet | La génération n'est pas `task up` ; le projet généré garde `task up`, vérifié par le golden repo rendu |
| VIII. Aucun fait de mémoire | respecté | Faits de Copier relus au tag v9.19.1, de Mermaid à sa documentation, de GitHub à sa page ; tout ce qui reste non vérifié est listé avec son porteur |
| IX. Aucun secret dans le dépôt | respecté | Le schéma ne déclare aucun champ pour un secret ; un test parcourt le code de la CLI ; Betterleaks tourne en hook et en CI |
| X. Aucune dépense cloud sans accord | respecté | Aucune commande cloud dans la CLI, aucun `tofu`, aucun dépôt GitHub créé |

Gate franchie, sans dérogation. Points de vigilance, rouverts au retour de conception : la recommandation « 1 template = 1 dépôt » de Copier (research RS-01), et les ADR-013 et ADR-005 dont la phase 3 fixe `declared_by` (H7).

## Project Structure

### Documentation (this feature)

```text
specs/002-blueprint-spec-cli/
├── spec.md              # spécification
├── checklists/
│   └── requirements.md
├── plan.md              # ce fichier
├── research.md          # décisions et points non vérifiés (RS-01 à RS-14)
├── data-model.md        # entités, résolution, combinaisons
├── quickstart.md        # scénarios de validation
├── contracts/
│   ├── spec-v1.md           # la spec projet v1
│   ├── cli.md               # les commandes validate et generate
│   ├── blueprint-layout.md  # disposition du blueprint, listes projet et blueprint
│   └── c4-architecture.md   # le schéma C4 du projet généré
└── tasks.md             # /speckit-tasks : 108 tâches
```

Fichiers que les tâches ajouteront à `specs/002-blueprint-spec-cli/` : `golden-inventory.md` (T052), `catalog-review-load.md` (T041), `generation-timing.md` (T104).

### Source Code (repository root)

```text
copier.yml                            modèle Copier : questions, _subdirectory, _skip_if_exists
cli/
├── pyproject.toml                    paquet standard, Python 3.12 au moins, sans uv
├── requirements.lock                 verrou à empreintes
├── README.md                         installation par pipx et par uv (ADR-003, condition 1)
└── src/celian/
    ├── cli.py                        validate, generate
    ├── strict_yaml.py                chargeur YAML strict
    ├── findings.py, rules.py         erreurs et règles hors schéma
    ├── validate.py                   schéma 2020-12 et règles
    ├── catalog.py, resolve.py        catalogue typé, résolution de la spec
    ├── guards.py, copier_run.py      gardes et appel de Copier
    ├── generate.py                   rendu atomique, copie de la spec
    └── c4.py                         texte Mermaid
schema/
├── catalog-entry.schema.json         version 2 (étape 5a)
├── spec.schema.json                  la spec projet v1
└── examples/{valid,invalid}/         exemples, un en-tête `# expect:` par exemple invalide
catalog/                              database, cache, identity, test-mail ; companions dans kubernetes-cluster
blueprints/
├── saas-b2b-inventory.yaml           inventaire du golden repo (T051)
└── saas-b2b/                         racine du rendu (_subdirectory)
    ├── {{_copier_conf.answers_file}}.jinja
    ├── docs/architecture.md.jinja
    ├── ...                           couche commune
    ├── {% if 'local' in targets %}local{% endif %}/
    └── {% if 'gcp' in targets %}gcp{% endif %}/
golden/saas-b2b/                      rendu de golden.yaml, ne s'édite plus à la main
scripts/golden/                       render.sh, compare.sh
tests/
├── cli/, spec/                       étapes 1 à 5b et 7
├── catalog/                          étape 5a
├── blueprint/                        essais, inventaire, couches, golden, projet second
└── matrix/                           combinaisons et C4
docs/adr/                             ADR-019 à ADR-022 (numéros proposés)
```

**Structure Decision** : une CLI et un blueprint dans le dépôt du générateur, `copier.yml` à la racine pour que Copier lise `_subdirectory`, schémas et exemples dans `schema/`. Le blueprint reprend l'arbre du golden repo : la couche commune est la racine, `local/` et `gcp/` sont des dossiers conditionnels.

## Conception

### Du fichier de spec au dépôt

`celian generate` enchaîne : lecture stricte du YAML, schéma 2020-12, règles hors schéma, résolution contre le catalogue, gardes de Copier, rendu dans un dossier voisin de la destination, puis renommage. Rien n'est écrit avant que la résolution n'ait réussi. Le détail est dans [contracts/cli.md](contracts/cli.md).

### Lien entre la spec et le catalogue

La spec nomme des valeurs abstraites. Une entrée de catalogue déclarée par la spec porte `abstract_value`, la valeur qu'elle sert. La résolution cherche `catalog/<brique>.yaml`, vérifie la valeur, puis choisit l'option de chaque cible visée : une seule sur `local`, une option par mode sur `gcp`. Elle refuse ce que la matrice ne couvre pas (principe I). Les briques déduites du profil et de la cible passent par la même résolution, sans champ de spec.

### Disposition du blueprint

Un modèle unique. La couche commune est la racine du sous-dossier de rendu, `local/` et `gcp/` sont des dossiers conditionnels. Les fichiers communs qui se branchent sur la cible sont gabarits, les autres sont copiés tels quels. [contracts/blueprint-layout.md](contracts/blueprint-layout.md) donne l'arbre, les règles de gabarit et les deux listes de propriété.

### Le golden repo, rendu du blueprint

La spec d'exemple est la spec du golden repo. La CI régénère, compare, et échoue sur toute différence en nommant le fichier. `.copier-answers.yml` est exclu : il change à chaque commit du blueprint.

### Schéma C4

Un module Python pur construit les blocs à partir de la résolution. Le modèle Copier les insère. Test de structure en CI, rendu vérifié par Lucas sur GitHub. [contracts/c4-architecture.md](contracts/c4-architecture.md).

### Catalogue

Version 2 du schéma d'entrée, cinq entrées, un contrôle qui liste les échéances. La charge de relecture se mesure avec ce contrôle.

### CI dans CELIAN

Trois jobs ajoutés à `ci.yml` : `cli` (étape 1), `golden-render` (étape 12) et `blueprint-matrix` (étape 13) ; le catalogue garde ses hooks existants. Les jobs du golden repo (`static`, `unit`, `e2e-lite`, `e2e-standard`, `scan-images`) restent tels quels : le golden repo est le rendu de la combinaison complète en `standard`, donc ils la couvrent.

## Étapes livrables

| Étape | PR proposée | Tâches | Dépend de | Récit |
| --- | --- | --- | --- | --- |
| 1 Socle de la CLI | `chore(cli): scaffold the celian package and its checks` | T001 à T008 | plan validé | socle |
| 2 Essais de Copier | `docs(adr): decide the blueprint layout, publication and templates` | T009 à T012 | 1 | US2 |
| 3 Schéma de spec v1 | `feat(schema): add the project spec schema v1 and its examples` | T013 à T021 | 1 | US1 |
| 4 `celian validate` | `feat(cli): add the validate command` | T022 à T029 | 1, 3 | US1 |
| 5a Catalogue complété | `feat(catalog): add the database, cache, identity and test-mail bricks and the schema v2` | T030 à T043 | plan validé | US7 |
| 5b Résolution | `feat(cli): resolve a project spec against the catalog` | T044 à T049 | 4, 5a | US3 |
| 6 Inventaire | `docs(blueprint): inventory the golden repo by layer and variable` | T050 à T054 | 1 | US5 |
| 7 `celian generate` | `feat(cli): add the generate command` | T055 à T062 | 2, 4, 5b | US2 |
| 8 Blueprint, commun | `feat(blueprint): add the saas-b2b blueprint, common layer` | T063 à T073 | 2, 6, 7 | US2 |
| 9 Blueprint, `local` | `feat(blueprint): add the saas-b2b blueprint, local layer` | T074 à T078 | 8 | US2 |
| 10 Blueprint, `gcp` | `feat(blueprint): add the saas-b2b blueprint, gcp layer` | T079 à T082 | 8 | US2 |
| 11 Schéma C4 | `feat(cli): generate the C4 architecture diagrams` | T083 à T089 | 5b, puis 8 à 10 | US4 |
| 12 Golden = rendu | `ci(golden): make the golden repo the render of the blueprint` | T090 à T095 | 8 à 11 | US5 |
| 13 Génération croisée | `ci(matrix): render every target and profile combination` | T096 à T103 | 12 | US6 |
| 14 Clôture | `docs(blueprint): measure generation time and document the blueprint` | T104 à T108 | 13 | polish |

Les étapes 2, 3, 5a et 6 avancent en parallèle après l'étape 1 (la 5a n'en a pas besoin : le catalogue a déjà son hook). Les étapes 9 et 10 avancent en parallèle après l'étape 8.

## Matrice de validation (principe I)

Chaque contrôle échoue en nommant la règle ou l'exigence qu'il porte.

| Contrôle | Ce qu'il vérifie | Où | Étape |
| --- | --- | --- | --- |
| V01 | hygiène du schéma : 2020-12, pas de `$ref` distant, clés inconnues refusées, `pattern` et `maxLength`, aucun champ de secret | `tests/spec/test_schema_hygiene.py` | 3 |
| V02 | exemples valides acceptés, invalides refusés avec leurs chemins, trois erreurs en une passe | `tests/spec/test_examples.py`, hook `spec-check` | 3, 4 |
| V03 | aucun nom de service du catalogue comme valeur ou clé de brique | `tests/spec/test_no_service_names.py` | 3 |
| V04 | `pattern` face à un saut de ligne final | `tests/spec/test_pattern_newline.py` | 3 |
| V05 | chargeur YAML strict, et accord avec celui du catalogue | `tests/cli/test_strict_yaml*.py` | 4 |
| V06 | `validate` : sorties, codes, aucun fichier écrit, plancher de l'environnement | `tests/cli/test_validate.py` | 4 |
| V07 | schéma d'entrée v2 du catalogue, `--list-expiry` | `tests/catalog/` | 5a |
| V08 | catalogue complet vert, charge de relecture écrite | `catalog-check`, `catalog-check-tests` | 5a |
| V09 | résolution : options, refus par règle, échec fermé, combinaisons | `tests/cli/test_resolve.py`, `test_combinations.py` | 5b |
| V10 | gardes de Copier : versions, `_tasks`, confiance, réglages, SHA | `tests/cli/test_guards.py` | 7 |
| V11 | génération : déterminisme, atomicité, spec copiée, durées | `tests/cli/test_generate.py` | 7 |
| V12 | aucune commande cloud, aucun secret, aucun réseau dans la CLI | `tests/cli/test_no_cloud_no_secret.py` | 7 |
| V13 | inventaire couvre le golden repo, rangé par couche | `tests/blueprint/test_inventory.py` | 6 |
| V14 | hygiène des gabarits : suffixe, `_tasks`, digests | `tests/blueprint/test_template_hygiene.py` | 8 |
| V15 | cible unique sans trace de l'autre | `tests/blueprint/test_single_target_no_trace.py` | 8 |
| V16 | listes projet et blueprint complètes | `tests/blueprint/test_ownership_lists.py` | 8 |
| V17 | chaque couche égale le golden repo | `tests/blueprint/test_layer_*.py` | 8 à 10 |
| V18 | C4 : contenu, structure, déterminisme | `tests/cli/test_c4*.py`, `tests/matrix/test_c4_matrix.py` | 11 |
| V19 | golden repo égal au rendu, seconde spec sans trace | `tests/blueprint/test_golden_equals_render.py`, `test_second_project.py`, job `golden-render` | 12 |
| V20 | cinq combinaisons : rendu, chemins, parité | `tests/matrix/test_combinations.py`, job `blueprint-matrix` | 13 |
| V21 | workflows et réglages du projet généré | `tests/blueprint/test_generated_workflows.py` | 13 |

### Exigences et critères

| Exigence | Étapes | Contrôles |
| --- | --- | --- |
| FR-001, FR-002 | 3, 6 | V01, V03 |
| FR-003 | 3, 5b | V02 |
| FR-004, FR-005 | 4 | V05, V06 |
| FR-006, FR-008 | 5b | V09 |
| FR-007 | 5a | V07, V08 |
| FR-009, FR-010 | 2, 7, 8 | V10, V14 |
| FR-011 | 7 | V10, V11 |
| FR-012 | 8, 12 | V15, V19 |
| FR-013 | 6, 8 | V13, V16 |
| FR-014 | 11 | V18 |
| FR-015 | 12 | V19 |
| FR-016 | 13 | V20 |
| FR-017 | 1, 7 | `test_packaging.py`, V12 |
| FR-018 | 7 | V12 |
| FR-019 | 14 | T104 |
| FR-020 | 13 | V21 |

| Critère | Preuve |
| --- | --- |
| SC-001, SC-002 | V02 |
| SC-003 | V11, V20 |
| SC-004 | V17, V19 |
| SC-005 | V20 |
| SC-006 | V19 |
| SC-007 | V18 |
| SC-008 | V08, T041 |
| SC-009 | T104 |
| SC-010 | V12, jobs de la CI, Betterleaks |

## Décisions prises par ce plan, à faire entrer dans des ADR

| ADR (numéro proposé) | Décision | Tâche |
| --- | --- | --- |
| ADR-019 | Un modèle unique, `copier.yml` à la racine, `_subdirectory`, suffixe sur les fichiers à variables seulement, golden repo devenu rendu, `.copier-answers.yml` hors du golden | T011 |
| ADR-020 | Spec v1 : champs, `schema_version`, valeurs abstraites, briques déduites, règle des noms de service, hébergement | T021 |
| ADR-021 | Catalogue version 2 : `abstract_value`, `absent`, `companions`, `individual`, standards, `blocking` sur les champs ouverts (H14) | T042 |
| ADR-022 | CI du projet généré : jobs sur kind, relecture obligatoire des propriétaires | T099 |

Aucune de ces décisions n'introduit de techno : un essai daté dans l'ADR suffit, sans benchmark, sauf avis contraire de Lucas.

## Ce qui n'est pas décidé ou pas mesuré

- Le contenu de `_commit` et son effet sur la mise à jour (T010 ; phase 4).
- Que la version de Mermaid de GitHub affiche C4 (T088).
- La version minimale de Python et l'outil du verrou (T001, T003).
- La part de fichiers qui deviennent gabarits, donc la dette de gabarit (T052).
- Le temps de génération sur 718 fichiers (T104).
- La classification du `README.md` entre projet et blueprint (T052).
- La compatibilité de StackExchange.Redis avec l'authentification de Memorystore, relevée comme non vérifiée par la recherche du 2026-12-01 : sans effet sur la phase 3, qui ne déploie rien ; à porter au premier apply.
- Le coût en minutes des jobs sur kind du projet généré (ADR-022, [FINOPS]).

## Risques suivis par ce plan

- R-11 : la découpe projet et blueprint est faite ici, l'épreuve est en phase 4.
- R-22, R-23 : conditions 1 à 10 de l'ADR-002 reprises par les gardes ; le BENCH n'a mesuré qu'un gabarit de quatre fichiers.
- R-24 : python-jsonschema revérifié le 2027-01-07.
- R-06 : cinq entrées de plus, charge mesurée en T041.
- R-04 : durée de génération mesurée en T104.
- R-43 : deux options au plus par brique ; l'option auto-hébergée est décrite en `not-covered` et refusée.
- H14 : sans champ ouvert non bloquant, la spec du golden repo ne se résout pas (dix champs ouverts existent déjà sur `gateway`, `gitops` et `secrets`) ; la décision est au DSI et à Lucas.
- À ouvrir par le DSI : double maintenance du golden repo et du blueprint avant l'étape 12 ; digest d'image écrit dans un fichier gabarit ; « 1 template = 1 dépôt » pour un second blueprint ; dette de gabarit ; doublon du chargeur YAML.

## Complexity Tracking

| Écart | Pourquoi | Alternative écartée |
| --- | --- | --- |
| Le chargeur YAML de la CLI duplique celui du catalogue (E4-1) | la CLI se distribue comme un paquet, le contrôle du catalogue tourne dans un hook sans le paquet | un module partagé : il demande d'installer le paquet dans le hook du catalogue |
| `copier.yml` à la racine, contre la recommandation « 1 template = 1 dépôt » | un seul blueprint dans le MVP, pas de second dépôt à protéger | dépôt séparé : repli de l'essai T009 |
| Schéma d'entrée du catalogue en version 2 | `absent`, `companions` et `abstract_value` changent des formes, pas seulement des champs | champs facultatifs en version 1 : fausserait la règle de `gcp` |
| C4 construit en Python, inséré par le modèle | la logique se teste en tests unitaires ; le modèle reste un gabarit | logique en Jinja : branches par cible dans un gabarit, non testables seules |
| Le golden repo n'est plus écrit à la main après l'étape 12 | supprimer la double maintenance (H1) ; il a été construit à la main avant tout gabarit, comme le demande la constitution | deux copies à tenir : le `diff -r` dérive |
