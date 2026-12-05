# Modèle de données : plugin Claude Code

Spec : [spec.md](spec.md). Plan : [plan.md](plan.md). Fichiers versionnés et
fichiers de travail, aucune base de données.

## Question (`plugin/data/questions.yaml`)

| Champ | Règle |
| --- | --- |
| `id` | identifiant stable, minuscules et tirets |
| `text` | texte en français, sans demande de secret |
| `default` | valeur par défaut ; pour le compte GitHub, fournie par le skill (`--github-account`), jamais lue par la CLI |
| `effect` | une phrase : ce que la réponse change |
| `spec_field` | chemin du champ de la spec v1 rempli |
| `when` | condition d'affichage, par exemple `targets contains gcp` ; absente, toujours |
| `kind` | `text`, `choice` (avec `choices`), `list` |

Règles : huit questions sans condition ou à condition `gcp` dans le parcours
par défaut ; trois questions d'hébergement à condition « une brique a deux
options couvertes » ; aucun `id`, `text` ni `spec_field` ne nomme un secret
(test).

## Réponses (dossier de travail, `celian-answers.yaml`)

| Champ | Règle |
| --- | --- |
| `version` | version du format |
| `answers` | dictionnaire `id` vers valeur |
| `updated_at` | horodatage de la dernière réponse |

Règles : jamais de secret ; une réponse rendue caduque par une autre est retirée
(FR-007) ; la reprise ne repose que les questions sans réponse (FR-017).

## Spec projet

La spec v1 de la phase 3 (`schema/spec.schema.json`), écrite par
`celian answers`, validée par `celian validate`.

## Résultat de vérification (`celian check --json`)

| Champ | Règle |
| --- | --- |
| `attempt` | numéro du passage, 0 pour l'initial, 3 au plus |
| `checks` | liste de `{name, status, duration_s, output_tail, files}` |
| `status` | `pass`, `fix` (code 1), `env` (code 2), `human` (code 3) |
| `reason` | pour `human` : `blueprint`, `limit`, `outside_zone` |

## Tentative (`.git/celian/`)

| Fichier | Contenu |
| --- | --- |
| `base-tree` | arbre du rendu enregistré juste après `generate` |
| `attempts` | nombre de passages faits |
| `last-check.json` | dernier résultat, pour `commit` |

## ADR du projet (`docs/adr/` du rendu)

| Élément | Source |
| --- | --- |
| en-tête YAML `spec_fields:` | la liste des champs couverts |
| décision, options, faits du catalogue | rendus par la CLI |
| contexte, conséquences | écrits par l'agent |
| raison de l'entretien | reprise mot pour mot de la spec |

Nombre : 2 (PC seul), 5 (GCP seul), 6 (les deux).

Précisions de l'étape 32 (E32-1 à E32-4) :

| Élément | Règle |
| --- | --- |
| nom du fichier | `ADR-001-targets.md`, `ADR-002-local-profile.md`, `ADR-003-database-hosting.md` à `ADR-006-secrets-hosting.md`, numéro fixé par champ |
| rendu | par `celian adr-write` (module `cli/src/celian/adr.py`), après `generate` ; relancé, il garde le texte de l'agent |
| texte de l'agent | entre `<!-- celian:agent context -->` (ou `consequences`) et `<!-- celian:agent end -->` ; `adr-check` refuse une section vide |
| reste du fichier | égal, octet pour octet, au rendu de la spec, des questions et du catalogue |

## Verrou (`celian.lock.yaml`)

| Champ | Règle |
| --- | --- |
| `catalog.sha256` | empreinte SHA-256 du catalogue lu : nom et SHA-256 de chaque `catalog/*.yaml`, dans l'ordre des noms |
| `catalog.verified_on` | `verified_on` le plus récent des options du catalogue |

Écrits par `generate` et `update`. `adr-write` et `adr-check` refusent (code 2)
un catalogue dont l'empreinte diffère.
