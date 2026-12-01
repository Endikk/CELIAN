# ADR-021. La spec projet v1 déclare quatre briques, une version, et l'hébergement sur GCP seulement

| Champ | Valeur |
| --- | --- |
| Statut | proposé |
| Date | 2026-12-01 |
| Auteur | [ARCHI], écrit par [DEV] à l'étape 3 de la phase 3 |
| Décideur | Lucas, en attente (le numéro est proposé, le DSI le confirme à la PR) |
| BENCH lié | [BENCH-001](../benchmarks/BENCH-001-format-spec.md) |
| Remplace | aucun ; corrige trois points des ADR-005, 007 et 013, listés en section Décision |

## Contexte et problème

L'[ADR-001](ADR-001-format-spec.md) a fixé le format (YAML, JSON Schema 2020-12) et laissé à la phase 3 le contenu du schéma v1, le nom du champ de version et les valeurs des briques. Les ADR-005, 007 et 013 ont proposé des noms de brique (`gateway`, `secrets`, `identity`) et dit que leur confirmation se ferait avec ce schéma. Le catalogue (ADR-009) demande pour chaque brique un `declared_by`, `spec` ou `target`, qu'il faut trancher.

La spec est versionnée dans le projet généré, donc modifiable par tout contributeur : elle se lit comme une entrée non fiable (ADR-001, condition 1). Elle ne porte aucun secret (US-012) et aucun nom de service (principe II, US-003).

Le contrat de départ est [contracts/spec-v1.md](../../specs/002-blueprint-spec-cli/contracts/spec-v1.md), les hypothèses H5 à H9 de la [spec 002](../../specs/002-blueprint-spec-cli/spec.md). Les motifs des chaînes viennent du relevé daté RS-15 de [research.md](../../specs/002-blueprint-spec-cli/research.md).

## Options considérées

Le format est déjà tranché par l'ADR-001. Les options de cet ADR portent sur le contenu.

| Option | Verdict | Raison principale |
| --- | --- | --- |
| A. Quatre briques déclarées (`database`, `cache`, `gateway`, `secrets`), le reste déduit de la cible et du profil | retenue | Une brique est déclarée seulement si l'utilisateur a un choix à faire ; chaque brique déclarée a une ligne `hosting` sur `gcp` |
| B. Toutes les briques du catalogue déclarées, y compris `identity`, `test-mail` et `gitops` | écartée | La ligne `gcp` d'`identity` garde des champs ouverts et aucune couche `gcp` ne la construit : la déclarer offrirait un choix qui ne mène à rien |
| C. Les clés de chaque secret dans la spec, comme BENCH-007 le proposait | écartée | Elle ferait entrer dans un fichier versionné des noms de secrets et le risque d'en voir arriver les valeurs (US-012, ADR-001, condition 4) |

Aucun BENCH nouveau : le choix ne met aucune techno en concurrence. Les chiffres du BENCH-001 valent pour le format, pas pour ce contenu.

## Décision

Le schéma est [schema/spec.schema.json](../../schema/spec.schema.json), `$schema` en 2020-12, `$id` sous le domaine réservé `celian.invalid`, aucun `$ref` hors du fichier.

**Version (H5).** `schema_version`, constante `1`, obligatoire : le même mot que `schema/catalog-entry.schema.json`. Une version inconnue est refusée par la constante ; la CLI nomme la version lue.

**Champs.** `project` (`name`, `description`, `owners`), `targets`, `profile`, `gcp` (`project_id`, `region`), `components`, `hosting`. Toute clé inconnue est refusée à chaque niveau. Aucun nom de propriété n'évoque un secret, à une exception : `secrets` nomme une brique, et le test d'hygiène ne l'admet que sous `components` et `hosting`. Les motifs et les bornes de chaque chaîne sont dans le schéma et dans RS-15 ; ceux de `project.name` (3 à 40 caractères), de l'identifiant GCP (6 à 30) et du compte GitHub (39 au plus) sont écrits par leurs sources, celui de la région est déduit d'un tableau, celui du slug d'équipe est une restriction non sourcée (RS-15).

**Valeurs abstraites (H6).** `database: postgres`, `cache: redis`, `gateway: gateway-api`, `secrets: kubernetes-secret`, chacune une énumération à une valeur. `redis` nomme le besoin et le catalogue le sert par Valkey (ADR-001, condition 2). Ajouter une valeur est un changement de schéma, donc de version après la GATE 3.

**Briques déclarées et déduites (H7).** La spec déclare les quatre ci-dessus. `kubernetes-cluster`, `gitops`, `identity`, `test-mail` et le miroir de registres se déduisent de la cible et du profil, et leur entrée de catalogue porte `declared_by: target`. `gateway` et `secrets` restent `declared_by: spec`, comme l'ADR-005 et l'ADR-007 le proposaient.

**Cibles et conditions.** `targets` est un sous-ensemble sans doublon de `local` et `gcp` ; une autre valeur échoue sur l'énumération, et la CLI écrit « hors matrice du MVP ». `profile` est obligatoire avec `local` et interdit sans (H8, cinq combinaisons). `gcp` et `hosting` sont obligatoires avec `gcp` et interdits sans. Le schéma l'exprime par `if`, `then`, `else`, et l'interdiction par `not: {}` : l'erreur porte alors le chemin du champ fautif (`/profile`), ce qu'un sous-schéma `false` ne donne pas avec python-jsonschema 4.26.0 (relevé à l'étape 3, le chemin sortait à la racine).

**Hébergement.** `hosting` n'existe que pour `gcp` : sur un PC, le principe III impose l'open source et ne laisse aucun choix à justifier. Il compte une entrée par brique de `components`, ni plus ni moins (schéma : les quatre clés sont obligatoires et seules admises). Chaque entrée dit `mode` (`managed` ou `self-hosted`) et une `reason` d'une ligne. `self-hosted` existe dans le schéma ; le schéma ne lit pas le catalogue, donc une option non couverte ou non proposée est refusée à la résolution (H2, R-43).

**Règle des noms de service (H9).** Aucune valeur d'un champ de brique ni aucune clé de `components` ou de `hosting` ne porte un nom de service du catalogue : le test `tests/spec/test_no_service_names.py` lit les `service` de `catalog/*.yaml` à l'exécution et le prouve. `project.description` et les `reason` sont du texte libre : un service y est accepté, et n'a aucun effet sur la génération.

**Ce que le schéma laisse à la CLI.** python-jsonschema 4.26.0 évalue `pattern` par `re.search` ; une chaîne qui finit par un saut de ligne passe un motif en `$` (T015, `tests/spec/test_pattern_newline.py`, RS-06). Le chargeur strict de la CLI refuse toute chaîne qui finit par un saut de ligne (RS-07), et `celian validate` répète la règle pour `reason`. Restent aussi à la CLI : les services contre le catalogue, la taille du fichier (T028), les alias, les clés de fusion et les clés en double.

**Ce que l'ADR corrige.**

- ADR-005 : l'ADR laissait ouvert le `declared_by` de `gateway`. La v1 le fixe à `spec`, avec la valeur `gateway-api`.
- ADR-007 : même point pour `secrets` (`declared_by: spec`, valeur `kubernetes-secret`). BENCH-007 plaçait dans la spec le nom et les clés de chaque Secret : la v1 n'en met aucun, parce que la spec ne porte ni secret ni nom de secret.
- ADR-013 : l'ADR écrit que la spec déclare `identity` (`declared_by: spec`). La v1 ne la déclare pas : `identity` se déduit de la cible `local` en profil `standard`, `declared_by: target`. L'entrée `catalog/identity.yaml` de l'étape 5a porte déjà `declared_by: target`.

Ces ADR sont acceptés : leur texte ne change pas, cet ADR fait foi pour la spec v1.

**Résultat de T020 (BENCH-001 rejoué sur le schéma v1).** Non rejoué le 2026-12-01. Le script `tests/bench/bench-001-validate.sh` demande uv, cue, pkl, score-compose et git, et le réseau (RS-09, lecture du 2026-12-01) ; la consigne de la phase interdit à un agent de le lancer. Lucas le lance sur son poste, puis le verdict (l'option A reste devant ou non) s'ajoute ici.

## Conséquences

### Positives

- Un projet est décrit en une page : une version, un nom, des cibles, quatre briques, et pour GCP un projet, une région et la raison de chaque mode.
- Les erreurs sortent toutes en une passe avec leur chemin : 23 exemples invalides, chacun avec les chemins et les mots-clés qu'il doit produire, et une spec à trois erreurs qui en rend trois.
- Aucun nom de service, aucun secret, aucune adresse e-mail n'entrent dans la spec.
- Les règles du schéma (hygiène) sont des fonctions testées sur un schéma volontairement mauvais : chacune a prouvé qu'elle peut échouer.

### Négatives

- Le motif de la région vient d'un tableau, pas d'une règle de Google : une région future d'une autre forme est refusée jusqu'à une nouvelle version du schéma.
- Le motif du slug d'équipe est restrictif et non sourcé : un slug avec un point ou un tiret bas est refusé à tort. Le nom d'une organisation reprend la règle d'un compte, sans source dédiée.
- La liste des chaînes réservées d'un identifiant GCP est ouverte (« such as `google` and `ssl` ») : le schéma n'en refuse que deux.
- `pattern` accepte un saut de ligne final : la sécurité repose sur la CLI. Un autre outil qui lirait le schéma seul laisserait passer la chaîne.
- Trois cas du contrat (alias YAML, clé en double, raison finissant par un saut de ligne) n'ont pas d'exemple invalide à l'étape 3, parce que le schéma ne les refuse pas. Ils arrivent avec la CLI (écart E3-1).
- Les quatre briques déclarées n'ont chacune qu'une valeur : l'énumération est un contrat, pas un choix. Elle s'élargit avec une version du schéma.

### Effet sur les cibles hors MVP

`targets` est une énumération : ajouter AWS ou Azure demande une nouvelle version du schéma et une nouvelle entrée de catalogue par brique. Rien dans la forme de la spec ne s'y oppose, et `hosting` reste propre à un cloud.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | Hygiène, motif et saut de ligne, noms de service, 29 exemples : `tests/spec/`, hook `cli-tests`, rouge prouvé avant le schéma |
| II. Spec abstraite, catalogue concret | respecté | Valeurs abstraites, noms de service refusés comme valeur et comme clé, test lu sur le catalogue |
| III. Managé sur le cloud, open source ailleurs | respecté | `hosting` ne vaut que pour `gcp` ; sur le PC, aucun choix à offrir |
| IV. Catalogue traçable | sans objet | Aucune techno ajoutée au catalogue ; le `declared_by` des entrées suit cet ADR |
| V. Gouvernance ouverte d'abord | sans objet | Aucun projet choisi ; JSON Schema et python-jsonschema relèvent de l'ADR-001 |
| VI. Récent mais éprouvé | sans objet | Aucune techno nouvelle |
| VII. Une commande pour démarrer | sans objet | La spec ne touche pas au démarrage ; `celian validate` arrive à l'étape 4 |
| VIII. Aucun fait de mémoire | respecté | Motifs sourcés ou marqués déduits dans RS-15, saut de ligne prouvé par un test, T020 non rejoué et dit |
| IX. Aucun secret dans le dépôt | respecté | Aucun champ de secret, `project_id` et propriétaires fictifs dans les exemples, test sur les noms de propriété |
| X. Aucune dépense cloud sans accord | respecté | Aucune ressource créée, aucun appel à un cloud |

### Dérogations

Aucune.

## Entrée au catalogue

Aucune : la spec n'est pas une brique du projet généré. Les `declared_by` des entrées du catalogue suivent la section Décision.

## Sources

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| [research.md](../../specs/002-blueprint-spec-cli/research.md), RS-15 | 2026-12-01 | Règles de l'identifiant GCP, de la région, du compte et de l'équipe GitHub, avec leurs URL |
| [research.md](../../specs/002-blueprint-spec-cli/research.md), RS-06 | 2026-12-01 | `pattern` et saut de ligne final dans python-jsonschema 4.26.0 |
| [spec.md](../../specs/002-blueprint-spec-cli/spec.md), H5 à H9 | 2026-12-01 | Hypothèses retenues par le DSI |
| [ADR-001](ADR-001-format-spec.md), conditions 1 à 4 | 2026-12-01 | Format, parseur, aucune référence distante, chaînes bornées |
| `tests/spec/` | 2026-12-01 | Le schéma passe l'hygiène, les 23 exemples invalides et les 6 valides donnent les résultats annoncés |
