# Data model : blueprint SaaS B2B, spec projet v1 et CLI

Les entités de la spec, avec leurs champs, leurs relations et leurs règles. Aucun code : la forme des fichiers est dans [contracts/](contracts/).

## Spec projet

Fichier YAML, entrée non fiable. Forme et règles : [contracts/spec-v1.md](contracts/spec-v1.md).

| Champ | Type | Règle |
| --- | --- | --- |
| `schema_version` | entier | égal à 1 |
| `project` | objet | `name`, `description`, `owners` |
| `targets` | liste de chaînes | sous-ensemble non vide de `local`, `gcp` |
| `profile` | chaîne | `lite` ou `standard`, si `local` est visée |
| `gcp` | objet | `project_id`, `region`, si `gcp` est visée |
| `components` | objet | une valeur fermée par brique déclarée |
| `hosting` | objet | par brique de `components`, `mode` et `reason`, si `gcp` est visée |

Relations : chaque clé de `components` désigne un fichier de `catalog/` du même nom ; chaque clé de `hosting` désigne une clé de `components`.

## Brique abstraite

Un nom du catalogue (`database`, `cache`, `gateway`, `secrets`, `kubernetes-cluster`, `gitops`, `identity`, `test-mail`). `declared_by` dit qui la déclare : la spec, ou la cible (H7). Une brique déclarée par la spec porte une valeur abstraite (`postgres`, `redis`, `gateway-api`, `kubernetes-secret`) que le catalogue nomme dans `abstract_value`.

## Entrée de catalogue

Telle que `schema/catalog-entry.schema.json` la définit, en version 2 après l'étape 4 : une entrée par brique, une entrée par cible, une ou deux options sur `gcp`. Ajouts de la version 2 : type de cible `absent`, attribut `companions`, valeur `individual`, standards `jwt`, `openid-connect` et `smtp`, champ `abstract_value`, et `blocking` sur chaque champ ouvert (`pending`, H14). Voir RS-10.

États d'une option de `gcp` utiles à la résolution :

| `validation` | `offered` | Effet sur la résolution |
| --- | --- | --- |
| `covered` | `true` | l'option se choisit |
| `covered` | `false` | refusée, `[not-offered]` |
| `not-covered` | `false` | refusée, `[not-covered]` |
| `not-covered` | `true` | impossible : le schéma le refuse |

## Résolution

Entrée : une spec valide et un catalogue. Sortie : pour chaque brique demandée et chaque cible visée, un `ResolvedBrick`, ou le refus.

| Champ de `ResolvedBrick` | Contenu |
| --- | --- |
| `brick` | nom de la brique |
| `target` | `local` ou `gcp` |
| `mode` | `oss` sur `local` ; `managed` ou `self-hosted` sur `gcp` ; `absent` quand la ligne le dit |
| `option_index` | position de l'option dans la liste de `gcp`, 0 pour une option seule |
| `service`, `version` | nom et version du catalogue (absents pour `absent`) |
| `companions` | composants de la cible, par exemple le miroir de registres sur `local` |

Règles de refus : `[no-entry]`, `[abstract-value]`, `[pending]` (champ ouvert bloquant, H14), `[status]`, `[not-covered]`, `[not-offered]`. Échec fermé : une combinaison qu'aucune règle ne classe est refusée. La résolution ne lit que le catalogue : les noms de service n'entrent jamais par la spec.

États d'une brique déduite de la cible et du profil : voir le tableau « Briques déclarées et briques déduites » de [contracts/spec-v1.md](contracts/spec-v1.md).

## Données du blueprint

Le dictionnaire que la CLI donne à Copier : les champs de projet, les cibles, le profil, les identifiants GCP, les valeurs partagées, la résolution et les blocs C4. Liste des questions : [contracts/blueprint-layout.md](contracts/blueprint-layout.md).

Valeurs partagées (reprise du data-model de la spec 001), que `platform.yaml` tient pour le golden repo et que la CLI calcule pour un rendu :

| Valeur | Source dans le rendu |
| --- | --- |
| `kubernetes_minor` | l'entrée `kubernetes-cluster` du catalogue, ou, tant que le catalogue ne porte pas la valeur, le blueprint |
| `postgres_major` | l'entrée `database` du catalogue (`version` de l'option `local`, majeure) |
| `cache_engine_line` | l'entrée `cache` du catalogue (ligne de la valeur unique, ADR-015, condition 16) |

Décision de l'inventaire (T052) : si le catalogue ne porte pas une de ces valeurs de façon exploitable, elle reste une constante du blueprint, dans un fichier non gabarit, et le test S21 la tient.

## Blueprint

| Élément | Contenu |
| --- | --- |
| Couche commune | tout ce qui est hors de `local/` et de `gcp/` dans le sous-dossier du modèle |
| Couche `local` | dossier conditionnel, présent si `local` est visée |
| Couche `gcp` | dossier conditionnel, présent si `gcp` est visée |
| Liste du projet | chemins en `_skip_if_exists` |
| Liste du blueprint | chemins que la mise à jour tient à jour |

## Combinaison

Un couple (cibles, profil) que le MVP propose :

| Cibles | Profil |
| --- | --- |
| `local` | `lite` |
| `local` | `standard` |
| `local`, `gcp` | `lite` |
| `local`, `gcp` | `standard` |
| `gcp` | aucun |

Une combinaison hors de ce tableau est refusée par la CLI (principe I).

## Schéma C4

Deux familles de blocs Mermaid, un contexte et un conteneurs par cible. Contenu et règles : [contracts/c4-architecture.md](contracts/c4-architecture.md).

## Transitions d'état d'un rendu

Pas de machine à états. Un rendu est atomique : la CLI écrit dans un dossier temporaire voisin de la destination, puis le renomme ; un échec laisse la destination intacte (la destination n'existe pas ou est vide au départ). La tâche T056 le teste.
