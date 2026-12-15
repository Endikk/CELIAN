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
| `rule` | pour `text` et `list` seulement : la forme du champ de la spec dite en mots, en une ligne ; `--pending` la donne avec la question, et le refus d'une réponse hors de sa forme la cite (E43-4) |

Règles : huit questions sans condition ou à condition `gcp` dans le parcours
par défaut ; trois questions d'hébergement à condition « une brique a deux
options couvertes » ; aucun `id`, `text` ni `spec_field` ne nomme un secret
(test).

## Réponses (dossier de travail, `celian-answers.yaml`)

| Champ | Règle |
| --- | --- |
| `version` | version du format |
| `answers` | dictionnaire `id` vers valeur |
| `updated_at` | horodatage de la dernière réponse, texte de la seule forme qu'écrit la CLI, `2026-12-01T09:00:00+00:00` (secondes, UTC) ; absent, ou le fichier est refusé (S40-5) |
| `delimiter` | délimiteur que le dernier `--pending` a tiré, attendu par le prochain `--set-file` ou `--set-stdin` puis retiré (S37-9), retiré aussi par le refus d'une réponse qui le contient (S39-3) ; il nomme aussi le fichier de `--set-file` (S39-2) ; absent sinon |

Règles : jamais de secret ; une réponse rendue caduque par une autre est retirée
(FR-007) ; la reprise ne repose que les questions sans réponse (FR-017). Un
fichier trouvé est montré au tech lead avant toute question (S37-7) ; une
réponse trouvée suit les règles d'une réponse tapée, et chaque réponse tient la
forme du champ de la spec qu'elle remplit, sans caractère d'une catégorie
Unicode qui commence par C (Cc, Cf, Cs, Co, Cn) ni U+2028 ou U+2029 ; un
fichier refusé ne montre aucune de ses valeurs (S39-1, S40-3). Le fichier
n'est jamais un lien, et s'écrit par `mkstemp`
puis `os.replace` (S37-4).

## Réponse libre (`.celian-answer-files/<délimiteur>`, à côté de `celian-answers.yaml`)

Un fichier par réponse de texte ou de liste, que l'agent écrit avec l'outil
Write et que `celian answers --set-file` lit puis retire (S39-2).

| Élément | Règle |
| --- | --- |
| dossier `.celian-answer-files` | à côté du fichier de réponses, hors de `~/.claude/` (S40-1) ; créé en 0700 ou refermé en 0700 par chaque `--pending`, qui y écrit un `.gitignore` portant `*` s'il en manque un (S41-4, S47-8) ; un lien, un objet qui n'est pas un dossier ou un dossier d'un autre compte rend le code 2 ; jamais destination de `celian generate` |
| nom du fichier | le délimiteur du dernier `--pending`, donc neuf à chaque réponse ; `--pending` imprime son chemin absolu, `answer_file`, et `--set-file ID` le reconstruit |
| contenu | la réponse, une ligne, 4096 octets au plus, en UTF-8 ; vide pour la réponse vide |
| lecture | par le descripteur du dossier, ouvert sans suivre de lien et vérifié (propriétaire, 0700) ; fichier ouvert sans suivre de lien ni attendre, régulier, de l'utilisateur (S40-2) |
| durée de vie | retiré par la CLI une fois lu ; un fichier refusé avant la lecture reste, le message le dit (`left unread`), et le `--pending` suivant retire tout fichier dont le nom a la forme d'un délimiteur (S40-4) |

## Spec projet

La spec v1 de la phase 3 (`schema/spec.schema.json`), écrite par
`celian answers`, validée par `celian validate`.

## Résultat de vérification (`celian check --json`)

| Champ | Règle |
| --- | --- |
| `attempt` | numéro du passage, 0 pour l'initial, 3 au plus |
| `checks` | liste de `{name, status, duration_s, output_tail, files, executable, log, wrong_tools, install}` |
| `status` | `pass`, `fix` (code 1), `env` (code 2), `human` (code 3) |
| `reason` | pour `human` : `blueprint`, `limit`, `outside_zone` ; pour `env` : `missing_tool`, `tool_in_project`, `wrong_tool` (E43-2), `preflight`, `timeout`, `busy`, `not_a_project`, `launch`, `git`, `adr_check` ; `null` sinon |

Une vérification : `name` est une entrée de la table fermée (`hooks-agent`,
`hooks`, `static`, `test`, `up`), `adr-check`, ou `zone`, `repository`,
`project`, `lock`, `git` pour un refus avant tout lancement. `status` vaut
`pass`, `fail`, `skipped`, `missing`, `timeout` ou `error` (`absent` retiré à la
fusion des étapes 32 et 33, E33-19). `executable` est le chemin absolu de l'outil lancé,
`log` le journal relatif au projet ; les deux valent `null` sans outil.
`files` : les chemins donnés à l'entrée, ceux qu'elle a modifiés, ou ceux
qu'un refus nomme. Ajouts de l'étape 33 (E33-8).
`output_tail` est la fin de la sortie, nettoyée, sans les lignes
`wrong tool:`. `wrong_tools` liste les outils que ces lignes nomment, chacun
un nom de `plugin/data/prerequisites.yaml`, quand la raison est
`wrong_tool` ; vide sinon. `install` est la commande que la CLI construit
seule pour ceux que pose `tests/tools/install.sh` du projet, ou `null` : rien
à installer, pas de dossier des outils valide, ou un chemin qui couperait la
ligne. Aucun texte du journal n'y entre (S43-1, S43-3).

## Tentative (`.git/celian/`)

| Fichier | Contenu |
| --- | --- |
| `base-tree` | arbre du rendu enregistré juste après `generate`, puis après chaque `update` de code 0 |
| `attempts` | nombre de passages faits, un par arbre différent ; remis à 0 par un `update` de code 0 |
| `last-check.json` | dernier résultat d'un passage qui a lancé les vérifications, avec l'arbre vérifié (`tree`), pour `commit` |
| `checks-left.json` | arbre et fichiers ignorés laissés par une vérification : le passage suivant les attribue au blueprint |
| `lock` | verrou d'un seul `check` ou `commit` à la fois (E34-1) |
| `logs/` | journaux complets, `<passage>-<entrée>.log`, 0600 dans un dossier 0700 ; `commit` écrit les siens sous le numéro du passage qui a rendu `pass` |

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
