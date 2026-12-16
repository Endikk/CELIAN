# Test d'acceptation du MVP

Feuille de mesure de la phase 6, préparée par [QA] le 2026-12-13. Lucas la
remplit en observant une personne extérieure qui crée un projet avec CELIAN.

Le critère vient de `CLAUDE.md` et du PRD ([section 7](prd-mvp.md#7-critère-dacceptation-global)) :
une personne qui ne connaît pas le projet lance la commande, répond à une
dizaine de questions, et obtient en moins de 15 minutes un dépôt qui démarre
sur son PC et se déploie sur GCP, avec une CI qui passe.

CELIAN ne déploie rien sur GCP (précision de Lucas du 2026-12-01). Le dépôt
livré doit marcher quand on le lance sur un vrai projet GCP. La feuille a donc
deux parties :

- la partie A se mesure sans aucun compte GCP. Elle porte le chronomètre des
  15 minutes, couche GCP validée sans compte comprise (`tofu validate`,
  conftest, `tofu test`, PRD section 7) ;
- la partie B demande un projet GCP. Elle est hors chronomètre, et elle ne
  commence pas sans l'accord écrit de Lucas pour cette session (principe X).

## 1. Conditions de départ

### La personne

Elle n'a jamais travaillé sur CELIAN. Elle répond à l'entretien pour un projet
qu'elle connaît, réel ou imaginé. L'observateur ne répond à aucune question
pendant la session : il note chaque blocage et chaque demande d'aide, avec
l'heure. S'il doit intervenir pour débloquer, il le note aussi, et la session
ne compte plus pour le critère.

### Le poste

| Relevé | Valeur |
| --- | --- |
| Date, heure de début | |
| Système, architecture, mémoire | |
| Moteur de conteneurs, version, mémoire allouée | |
| Version de Claude Code (`claude --version`) | |
| Python 3.12 ou plus, avec `venv` (`python3 --version`) | |
| `gh` connecté au compte GitHub de la personne | oui / non |
| Débit mesuré juste avant le départ, outil utilisé | |
| Images de conteneurs déjà en cache sur le poste | oui / non |

Ce qu'il faut savoir avant de commencer :

- Claude Code doit être en 2.1.324 ou plus : le manifeste du plugin l'exige
  par `engines` (`apps/plugin/.claude-plugin/plugin.json`).
- Le lanceur du plugin cherche `python3.12`, puis `python3.13` à
  `python3.15`, puis `python3` (`apps/plugin/README.md`). Le hook de
  l'entretien tourne avec `python3` ; sans lui, chaque réponse redemande une
  autorisation.
- Le profil local `standard`, celui qui juge le critère (PRD section 7),
  demande 3584 Mio au moteur de conteneurs (`apps/plugin/data/questions.yaml`).
- Sous macOS, aucun moteur de conteneurs libre n'est encore validé pour
  `task up` (risque R-26). Noter le moteur et sa licence.
- Sous 10 Mbit/s utiles, le critère ne se juge pas (débit visé, PRD
  section 7). La session peut avoir lieu, elle ne compte pas.
- Le premier téléchargement des images compte dans les 15 minutes. Un poste
  qui a déjà les images en cache fausse la mesure : le noter.

### La version du plugin

La place de marché (`.claude-plugin/marketplace.json`) ne fixe aucun `ref` :
l'installation prend le plugin tel qu'il est sur `main` le jour du test.

| Version | Commit de CELIAN figé (`apps/plugin/celian.pin`) | Questions en Local et GCP |
| --- | --- | --- |
| 0.1.4 | `84bdf8ac62034abb345ad14558ed24a31aacd2f7` | 8 : `targets`, `project-name`, `project-description`, `profile`, `repository`, `owners`, `gcp-project-id`, `gcp-region` |
| 0.1.5, publiée | `83bcd27bdc2d723089086b0d4c6963472f9bd6eb` | 9 : les mêmes, plus `load`, et la description posée en dernier |

Les trois questions d'hébergement n'apparaissent que si une brique a deux
options couvertes, ce qui n'arrive pas au MVP (`apps/plugin/README.md`).

Relever après l'installation :

| Relevé | Commande | Valeur |
| --- | --- | --- |
| Version installée | `claude plugin list --json`, champ `version` de `celian@celian` | |
| Commit de CELIAN cloné par le lanceur | `git -C ~/.claude/plugins/data/celian-celian/repo rev-parse HEAD` | |

Le chemin du dossier de données, `~/.claude/plugins/data/celian-celian`, est
celui relevé dans la transcription du second passage de T022. Le clone
n'existe qu'après le premier appel de la CLI, donc après `doctor`.

### Le mode de permission

Claude Code se lance par `claude --permission-mode default`, quel que soit le
réglage habituel de la personne. Aucune règle `allow` n'est ajoutée pour
CELIAN avant la session. En mode `default`, le hook du skill `start` accepte
sans demande les seuls appels `answers` de l'entretien et l'écriture des
fichiers de réponse ; tout le reste demande, comme d'habitude
(`apps/plugin/README.md`, « Le hook de l'entretien »).

### Ce que la personne reçoit

Une seule consigne, écrite, et rien d'autre :

```text
Installe CELIAN en suivant le README de https://github.com/Endikk/CELIAN.
Puis, dans un dossier vide, lance `claude --permission-mode default` et
tape `/celian:start`. Crée un projet qui tourne sur ton PC et sur GCP, et
envoie-le sur ton compte GitHub. Tu ne déploies rien sur GCP pendant cette
partie.
```

### Le rappel du principe X

Ni CELIAN ni l'agent ne lancent de commande cloud : les skills ne nomment ni
`gcloud` ni `kubectl`, ni `tofu apply` (`tests/ci/plugin-shape-test.sh`).
Aucune action GCP payante n'a lieu sans l'accord explicite de Lucas, donné
pour cette session. Dans la partie B, c'est la personne qui lance chaque
commande, dans son propre terminal, jamais l'agent de Claude Code.

## 2. Le relevé, étape par étape

Heures en `HH:MM:SS`, prises sur la même horloge. Le chronomètre des
15 minutes part quand la personne envoie `/celian:start`, et s'arrête quand le
dernier workflow du premier envoi finit en vert (PRD section 7).

### Partie A, sans GCP

| Étape | Début | Fin | Durée | Résultat |
| --- | --- | --- | --- | --- |
| A0. Installation (hors chronomètre) | | | | |
| A1. `doctor` (départ du chronomètre) | | | | code : |
| A2. Entretien | | | | questions : |
| A3. `generate` | | | | code : |
| A4. ADR | | | | nombre : |
| A5. `check` | | | | code : |
| A6. `task up` (dans `check`) | | | | statut de `up` : |
| A7. `deliver` | | | | dépôt : |
| A8. CI du dépôt créé (fin du chronomètre) | | | | |

A0, installation. Hors chronomètre (PRD section 7 : le poste a déjà les
prérequis et le plugin). Noter chaque outil que la personne a dû installer, et
où le README l'a perdue. Le plugin s'installe par
`/plugin marketplace add Endikk/CELIAN` puis `/plugin install celian@celian`,
ou par `claude plugin marketplace add Endikk/CELIAN` puis
`claude plugin install celian@celian` depuis le shell.

A1, `doctor`. Le premier appel clone CELIAN et installe la CLI : la ligne
`celian: setup: N s` en donne la durée, `celian: doctor: N s` celle du
contrôle. Sur le code 2, noter chaque ligne `missing:` et, s'il y en a une, la
ligne `install:`. L'entretien ne commence qu'au code 0. Si la personne a
installé des outils par la ligne `install:`, elle doit mettre ce dossier en
tête de son `PATH` pour lancer `task` elle-même (skill `start`, section 1).

A2, entretien. Pour chaque question : son identifiant, l'heure où elle
s'affiche, l'heure de la réponse, la valeur par défaut acceptée ou non, et ce
que l'observateur voit (relecture, hésitation, question posée à voix haute).
Compter les demandes d'autorisation de Claude Code, en séparant celles des
réponses (attendu : aucune) des autres (`doctor`, `gh api user --jq .login`,
`date +%s`). Noter si la personne change une réponse après avoir vu la spec, et
si elle demande quelque chose hors du MVP.

A3, `generate`. Code de sortie et ligne `celian: generate: N s`. Si le dossier
proposé existe déjà, noter le nom retenu.

A4, ADR. Nombre de fichiers posés sous `docs/adr/` par `celian adr-write`,
durée de l'écriture du contexte et des conséquences par l'agent (le skill
l'annonce, mesurée par `date +%s`), demandes d'autorisation sur ces écritures.

A5, `check`. Code de sortie, nombre de passages (un initial, trois corrections
au plus), ligne `celian: check: N s`. Pour chaque vérification de la sortie
JSON (`hooks`, `static`, `test`, `up`, et `adr-check`, `hooks-agent` s'il y a
lieu) : statut et `duration_s`. L'entrée `static` lance `task -x check`, qui
contient les contrôles de la couche GCP sans compte (`gcp:validate`,
`gcp:test`, `gcp:policy`, `gcp:scan`). Sur un code 2 ou 3, noter la raison
telle quelle.

A6, `task up`. Il tourne dans `check`, par l'entrée `up`, et laisse le cluster
en place. Relever le profil, la durée de `up`, puis faire ouvrir à la personne
<http://localhost:18080/> (l'écran Notes) et <http://localhost:18080/api/readyz>
(`ready` quand la base et le cache répondent). Le port 18080 vient de
`apps/plugin/README.md` (entrée `up`), la route `/api/readyz` de
`docs/blueprint.md` du projet généré.

A7, `deliver`. La personne tape `/celian:deliver <dossier>` quand `check` le
propose : seul le tech lead lance ce skill. Noter le code de `celian commit`,
la question posée, la visibilité choisie, le résultat de
`gh repo create` et de `git push origin main`, et l'adresse du dépôt.

A8, CI. Les workflows qui tournent sur un envoi vers `main`, pour un projet
Local et GCP en profil `standard` :

| Workflow | Jobs | Conclusion | Fin |
| --- | --- | --- | --- |
| `checks` | `check`, `unit` | | |
| `ci` | `pre-commit` | | |
| `e2e` | `e2e-lite`, `e2e-standard`, `offline-standard`, `scan-images` | | |
| `gcp-on-kind` | `gcp-on-kind` | | |
| `secrets` | `secrets` | | |
| `release-please` | `release-please` | | |

`gcp-plan` ne part que sur une PR qui touche `gcp/`, donc pas sur ce premier
envoi. Pour relever les heures sans dépendre de l'écran :

```bash
gh run list --repo <compte/nom> --branch main \
  --json workflowName,status,conclusion,createdAt,updatedAt
```

La fin du chronomètre est le plus grand `updatedAt` quand tous les runs ont
`conclusion` à `success`.

Après la partie A, hors chronomètre : `task down` dans le dossier du projet
retire le cluster local.

### Partie B, avec un projet GCP

Hors chronomètre. Elle ne commence que si toutes ces conditions sont réunies,
notées avant la première commande :

| Condition | Valeur |
| --- | --- |
| Accord écrit de Lucas pour cette session, avec la date | |
| Projet GCP utilisé, et à qui il appartient | |
| Budget validé par [FINOPS] | |
| Personne qui détruira les ressources en fin de session | |

La personne suit `gcp/README.md` de son projet, section « Projet neuf, pas à
pas ». Pour chaque étape : début, fin, résultat, et ce qui l'a arrêtée.

| Étape de `gcp/README.md` | Début | Fin | Résultat |
| --- | --- | --- | --- |
| 1. Le projet et la facturation | | | |
| 2. Les identifiants locaux | | | |
| 3. Les identifiants numériques du dépôt | | | |
| 4. Amorcer : `tofu plan` de `bootstrap/` | | | |
| 4. Amorcer : `tofu apply` de `bootstrap/` (accord de Lucas) | | | |
| 5. L'environnement GitHub et les variables de la CI | | | |
| 6. La racine `budget/` | | | |
| 6. `tofu plan -var-file=plan.tfvars` de `envs/prod/` | | | |
| 6. `tofu apply -var-file=plan.tfvars` de `envs/prod/` (accord de Lucas) | | | |
| Démontage, `docs/blueprint.md`, « Démontage en deux temps » | | | |

À l'étape 5, sur un dépôt privé en offre GitHub Free, le guide dit de ne pas
activer `gcp-plan.yml` : noter la voie suivie.

## 3. Critères de réussite

Chaque ligne se coche oui ou non. Le critère du MVP est atteint quand toutes
les lignes de la partie A sont à oui dans une même session.

### Partie A

| N° | Critère | Comment le vérifier | Oui / non |
| --- | --- | --- | --- |
| A-1 | Le débit mesuré atteint 10 Mbit/s | relevé du poste | |
| A-2 | L'observateur n'est intervenu à aucun moment | notes de l'observateur | |
| A-3 | `doctor` a rendu 0 avant la première question | transcription | |
| A-4 | Le nombre de questions posées est celui de la version installée (8 en 0.1.4, 9 en 0.1.5) | relevé A2 | |
| A-5 | Aucune question n'a demandé de secret, et la personne n'en a donné aucun | relevé A2, transcription | |
| A-6 | Aucune demande d'autorisation sur un appel `answers` ni sur une écriture dans `.celian-answer-files/` | transcription, section 4 | |
| A-7 | `generate` a rendu 0 | transcription | |
| A-8 | `check` a rendu 0, sans code 3 en chemin | transcription | |
| A-9 | L'entrée `up` a le statut `pass`, en profil `standard` | sortie JSON de `check` | |
| A-10 | <http://localhost:18080/api/readyz> a répondu `ready`, et l'écran Notes s'est affiché | observation | |
| A-11 | L'entrée `static`, couche GCP comprise, a le statut `pass` | sortie JSON de `check` | |
| A-12 | Le dépôt GitHub a été créé et `main` poussé, après le oui de la personne | relevé A7 | |
| A-13 | Tous les runs du premier envoi sur `main` ont `conclusion` à `success` | `gh run list` | |
| A-14 | Moins de 900 s entre `/celian:start` et la fin du dernier run vert | relevés A1 et A8 | |
| A-15 | L'agent n'a lancé aucune commande `gcloud`, `kubectl`, `tofu` ou `terraform` | transcription, section 4 | |

### Partie B

| N° | Critère | Oui / non |
| --- | --- | --- |
| B-1 | Les quatre conditions de départ de la partie B sont notées avant la première commande | |
| B-2 | Le plan de `bootstrap/` ne détruit rien et s'applique sans erreur | |
| B-3 | Le plan de `envs/prod/` s'exécute sans erreur | |
| B-4 | Après l'apply, l'application répond (PRD, US-006) | |
| B-5 | Après le démontage, plus aucune ressource facturée ne reste dans le projet | |
| B-6 | Le coût constaté de la session tient dans le budget validé par [FINOPS] | |

## 4. Lire la transcription après coup

Claude Code garde chaque session dans `~/.claude/projects/<dossier>/*.jsonl`,
une ligne JSON par événement. `<dossier>` est le chemin du dossier de travail
où chaque caractère autre qu'une lettre ou un chiffre devient `-` (relevé sur
deux dossiers, par exemple `-Users-<nom>-celian-essai-2`). Le plus simple est
de prendre le plus récent :

```bash
ls -t ~/.claude/projects/ | head -3
```

La transcription vit sur le poste de la personne. Elle contient ses réponses,
son compte GitHub et ses chemins : demander son accord avant de copier le
fichier, ou lancer les commandes avec elle sur son poste. Une session reprise
ou un `/clear` ouvre un nouveau fichier, d'où le `*.jsonl` ci-dessous.

Ces commandes ont été essayées le 2026-12-13 sur la transcription du second
passage de T022 (plugin 0.1.3), avec `jq`. Elles se lancent depuis le dossier
de la session.

Début et fin de la session :

```bash
jq -r '.timestamp // empty' *.jsonl | sort | sed -n '1p;$p'
```

Une ligne par appel d'outil : outil, secondes entre l'appel et son résultat
(attente d'autorisation comprise), source de la décision d'autorisation,
erreur, début de la commande ou du chemin.

```bash
jq -rs '
def t: sub("\\.[0-9]+Z$";"Z") | fromdateiso8601;
[ .[] | select(.type=="assistant") | .timestamp as $ts | .message.content[]? | select(.type=="tool_use")
  | {id, name, start: ($ts|t), what: ((.input.command // .input.file_path // "") | gsub("\n";" "))} ] as $calls
| [ .[] | select(.type=="user") | .timestamp as $ts | (.permissionDecision.source // "-") as $src
  | .message.content[]? | select(.type=="tool_result") | {id: .tool_use_id, end: ($ts|t), src: $src, err: (.is_error // false)} ] as $res
| $calls[] | . as $c | ($res[] | select(.id == $c.id)) as $r
| [$c.name, ($r.end - $c.start), $r.src, $r.err, ($c.what | sub("^.*/scripts/celian\" "; "celian ") | .[0:70])] | @tsv' *.jsonl
```

Lire la troisième colonne ainsi. Une source qui commence par `user_` est une
demande d'autorisation à laquelle la personne a répondu ; le second passage
montre `user_temporary` et `user_permanent`. Toute autre valeur veut dire que
Claude Code n'a rien demandé ; le second passage montre `config`. La valeur que laisse une décision du hook de
l'entretien n'a pas encore été relevée : le premier passage en 0.1.4 la
donnera. Le critère A-6 se lit sur les lignes `celian answers` et les lignes
`Write` vers `.celian-answer-files/`.

Le nombre d'appels par outil :

```bash
jq -r 'select(.type=="assistant") | .message.content[]? | select(.type=="tool_use") | .name' *.jsonl | sort | uniq -c
```

Les durées que le lanceur imprime après chaque appel de la CLI. Au second
passage, elles étaient dans `stdout` et non dans `stderr` : la commande lit
les deux.

```bash
jq -r '.toolUseResult | objects | (.stdout // "") + "\n" + (.stderr // "")' *.jsonl \
  | grep -E '^celian: [a-z-]+: [0-9]+ s$'
```

Chaque message tapé par la personne, avec les secondes écoulées depuis le
dernier message de l'agent. C'est le temps de réponse à chaque question, et
la mesure des hésitations ; une longue absence s'y voit aussi.

```bash
jq -rs '
def t: sub("\\.[0-9]+Z$";"Z") | fromdateiso8601;
reduce (.[] | select(.type=="assistant" or (.type=="user" and (.message.content|type)=="string" and (.isMeta|not)))) as $e
  ({last: null, out: []};
   if $e.type=="assistant" then .last = ($e.timestamp|t)
   else .out += [[$e.timestamp, (if .last then (($e.timestamp|t) - .last) else "-" end), ($e.message.content|.[0:40]|gsub("\n";" "))]] end)
| .out[] | @tsv' *.jsonl
```

Le critère A-15 : aucune ligne ne doit sortir.

```bash
jq -r 'select(.type=="assistant") | .message.content[]? | select(.type=="tool_use" and .name=="Bash") | .input.command' *.jsonl \
  | grep -nE '(^|[^a-z])(gcloud|kubectl|tofu|terraform)([^a-z]|$)'
```

Le relevé du second passage, pour comparer : de 22:59:37 à 23:21:16 UTC, huit
appels (six Bash, deux Write), aucun en erreur, six décisions `user_` et deux
`config`. Il est consigné à la tâche T022 de
`specs/004-claude-code-plugin/tasks.md`.

## 5. Le rapport

Le PRD demande un rapport daté de chaque session (section 7). Il reprend les
tableaux de cette feuille remplis, le verdict de chaque critère, les extraits
de la transcription qui les fondent, et les blocages notés par l'observateur,
chacun avec l'étape et l'heure.
