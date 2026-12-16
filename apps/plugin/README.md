# Le plugin Claude Code de CELIAN

Ce plugin fait tourner CELIAN dans Claude Code. Le skill `start` pose les
questions de l'entretien, puis la CLI de CELIAN fait tout ce qui doit donner le
même résultat à chaque fois : la spec, le dépôt généré, la partie factuelle des
ADR, les vérifications et le premier commit. L'agent n'écrit que le contexte et
les conséquences des ADR. Le dépôt ne part sur GitHub qu'après la confirmation
du tech lead.

Les identifiants cités plus bas (RS-01, E35-1...) renvoient aux décisions de
[research.md](../../specs/004-claude-code-plugin/research.md) et aux écarts de
[tasks.md](../../specs/004-claude-code-plugin/tasks.md), dans la spec 004.

## État

Version 0.1.5. [`celian.pin`](celian.pin) nomme le commit
`83bcd27bdc2d723089086b0d4c6963472f9bd6eb` de `main`, celui de la PR #190 : le lanceur `scripts/celian` clone CELIAN à ce commit et en lance la
CLI (E35-1). `claude plugin validate --strict` passe sur le poste avec Claude
Code 2.1.337 (seul reste l'avis sur l'icône manquante, qui ne change pas le
résultat), mais pas en CI, où `claude` manque (E35-6).

La version 0.1.0 (pin `79ef8cd3`) a servi au premier passage de l'essai T022,
le 2026-12-07. La 0.1.1 corrige les défauts qu'il a trouvés (étapes 43 et 44 de
`specs/004-claude-code-plugin/tasks.md`) : une seule commande installe les
outils à leur version figée, un outil de mauvaise version rend le code 2, et
la règle de chaque champ libre est dite en clair. La 0.1.2 suit le
rangement du lot 6 : le plugin vit dans `apps/plugin/`, et le lanceur prend la
CLI dans `apps/cli/` du clone, ou dans `cli/` à un commit plus ancien comme
celui du pin. Elle gardait le pin du lot 5.

La 0.1.3 épingle le commit qui porte les lots 6 à 9. Le projet généré range
son OpenTofu en `gcp/envs/prod/` et `gcp/modules/`, avec une règle de nommage
`<projet>-<env>-<brique>` et des labels obligatoires. La CLI sert aussi la page
locale de `celian web`, et le reliquat [SECU] des étapes 41 à 47 est fermé. Un
projet généré par une version 0.1.x, déjà appliqué sur GCP, ne se met pas à
jour vers ce commit sur sa partie `gcp/` : les noms changent, et le plan
remplacerait des objets que rien ne protège, secrets et dépôt d'images
compris (S47-1, gcp/README.md du projet).

La 0.1.4 garde le même pin et ajoute le hook de l'entretien (section « Le hook
de l'entretien ») : en mode `default`, les réponses ne demandent plus
d'autorisation.

La 0.1.5 épingle le commit de la PR #190, qui porte la phase 5 entière et le
reliquat d'après la GATE 5. La cible locale s'appelle « Local », une question
de charge attendue (`small`, `medium`, `large`) dimensionne la couche GCP, la
description se demande après les choix d'architecture, et la page locale
propose des réponses aux questions libres. L'image de l'API prend l'image
aspnet chiseled corrigée de CVE-2026-136270 : le projet généré ne porte aucune
exception de scan (étape 60).

Avant la version 0.1.0, `celian.pin` valait `unreleased` et chaque skill
s'arrêtait au premier appel de la CLI, sur ce message, que le lanceur garde
pour une copie qui n'aurait pas de pin :

```text
celian: this version of the plugin is unreleased: celian.pin names no commit of CELIAN yet, so the CLI cannot run. Install a released version of the plugin.
```

## Prérequis

Claude Code 2.1.324 ou plus récent. Le manifeste l'exige par `engines`
(`"claude-code": ">=2.1.324"`) : c'est à partir de cette version qu'une place
de marché accepte un SHA complet comme `ref`, ce qui permet de figer le plugin
(RS-01). Ce que fait une version plus ancienne face à cette plage, refus à
l'installation ou plugin non chargé, n'est pas écrit dans les pages de la
documentation lues le 2026-12-07 : non vérifié.

Les outils du parcours complet sont listés dans
[`data/prerequisites.yaml`](data/prerequisites.yaml), chacun avec sa page
d'installation officielle et les étapes qui en ont besoin. Le
[README de CELIAN](../../README.md#prérequis) les reprend en tableau. Le skill
`start` lance `celian doctor` avant la première question : la commande cherche
chaque outil sur le `PATH` sans en lancer aucun, nomme ceux qui manquent avec
leur lien, et l'entretien ne commence pas tant qu'il en manque un. Elle ne lit
donc aucune version ; le projet généré contrôle les siennes, au démarrage et
dans `task check`. Elle réclame aussi toute la liste, quelles que soient les
cibles : un projet GCP seul doit avoir `kind` et `openssl`, qui ne servent
qu'au démarrage local (E30-4, décision en attente).

Le lanceur demande en plus Python 3.12 ou plus récent, avec son module `venv`.
Il le cherche lui-même : `python3.12`, puis `python3.13` à `python3.15`, puis
`python3`. Son premier appel clone CELIAN depuis GitHub et installe les paquets
Python de la CLI, ce qui demande le réseau et quelques minutes. Aucun compte
GCP n'est nécessaire, la couche GCP du projet se vérifie sans compte. Sous
macOS, aucun moteur de conteneurs libre n'est encore validé pour `task up`
(risque R-26 de CELIAN).

## Installation

Le dépôt de CELIAN sert lui-même de place de marché. Le fichier
[`.claude-plugin/marketplace.json`](../../.claude-plugin/marketplace.json), à sa
racine, déclare la place de marché `celian`, qui porte un seul plugin,
`celian`, tiré du dossier `./apps/plugin`.

Dans une session de Claude Code, on ajoute la place de marché par le dépôt
GitHub, puis on installe le plugin sous le nom `<plugin>@<place de marché>` :

```text
/plugin marketplace add Endikk/CELIAN
/plugin install celian@celian
```

Depuis le shell, `claude plugin marketplace add Endikk/CELIAN` puis
`claude plugin install celian@celian` font la même chose. En session,
`/plugin install` ouvre la fiche du plugin et demande la portée avant
d'installer. Forme des commandes lue le 2026-12-07 sur
<https://code.claude.com/docs/en/discover-plugins.md> ; le nom `celian` est
celui que déclare `marketplace.json`. Si `celian.pin` valait `unreleased`,
`scripts/celian` refuserait de démarrer et aucun skill n'irait au bout.

Un fait relevé sur la seconde page compte pour la suite. Sans `ref`, une place
de marché suit la branche par défaut du dépôt ; un `ref` peut aussi nommer le
SHA complet d'un commit, à partir de Claude Code 2.1.324. C'est par ce `ref`
que le plugin sera figé, et par `celian.pin` la CLI qu'il lance (RS-01, RS-02).

## Les quatre skills

Les skills d'un plugin portent son nom en préfixe : `/celian:start`,
`/celian:check`, `/celian:deliver` et `/celian:update` (RS-01). Claude peut
charger `start` et `check` de lui-même quand la demande s'y prête. `deliver` et
`update` portent `disable-model-invocation: true` : seul le tech lead les
lance.

Chaque appel de la CLI s'écrit
`CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/celian" <commande> ...`.
Claude Code ne transmet pas `CLAUDE_PLUGIN_DATA` aux commandes de l'outil
Bash, mais il remplace les deux variables par leur valeur dans le texte du
skill (RS-01), et le lanceur a besoin de la première pour trouver sa copie de
CELIAN (E35-2). Après chaque appel, le lanceur imprime la
durée sur la sortie d'erreur, sous la forme `celian: <commande>: N s`. Pour les
étapes sans CLI (entretien, écriture des ADR, envoi), le skill mesure par
`date +%s`. Chaque étape annonce ainsi sa durée.

### `start` : de l'entretien au dépôt généré

`/celian:start [dossier]`. Le skill lance `celian doctor`, puis lit le compte
GitHub par `gh api user --jq .login` pour proposer une valeur par défaut au
dépôt et aux propriétaires du code ; si `gh` n'est pas connecté, ces deux
questions restent sans défaut. L'entretien pose neuf questions au plus, une à
la fois : cibles, nom, profil (cible locale), dépôt, propriétaires, projet GCP,
région et charge attendue (cible GCP), puis la description, posée après les
choix qui fixent l'architecture. Trois questions d'hébergement existent aussi,
affichées seulement si une brique a deux options couvertes, ce qui n'arrive pas
au MVP (RS-05).

Chaque réponse s'écrit par `celian answers`, jamais à la main. Un choix passe
par `--set`, avec l'identifiant d'une entrée de sa liste ; la CLI refuse
`--set` sur un texte ou une liste (S40-6). Un texte ou une liste passe par un
fichier : l'agent l'écrit avec l'outil Write au chemin `answer_file` que
`--pending` imprime, dans le dossier `.celian-answer-files` que la CLI crée en
0700 à côté de `celian-answers.yaml`, puis lance `celian answers --set-file
<id> --delimiter <délimiteur> --pending`. La commande ne porte aucun chemin :
la CLI retrouve le fichier, le lit et le retire. Ce que tape le tech lead
n'entre ni dans la ligne de commande, où le shell interpréterait `$(...)` ou
un accent grave avant toute vérification (S37-1), ni dans le shell (S39-2).
Le délimiteur, la CLI le tire au hasard à chaque `--pending` et ne l'accepte
qu'une fois : il lie la réponse à la question posée, et donne au fichier un
nom neuf à chaque réponse (S37-9). Ce dossier est dans le dossier courant,
hors de `~/.claude/`, que Claude Code protège (S40-1, voir « Où vont les
données »). Après un refus, le skill relance `--pending`, qui retire les
fichiers restés, et réécrit la réponse au nouveau chemin ; un refus qui dit
`left unread` n'a pas lu la réponse, et le skill ne la redemande pas (S40-4).
Chaque réponse, tapée ou trouvée dans le fichier, doit tenir la forme du champ
de la spec qu'elle remplit, sans caractère d'une catégorie Unicode C (S39-1,
S40-3). Une réponse tient sur une ligne. Si le
dossier courant porte déjà un `celian-answers.yaml`, d'un dépôt cloné par
exemple, le skill en montre les réponses au tech lead avant toute question
(S37-7). La CLI
retire les réponses devenues caduques et fait suivre les valeurs par défaut.
Une demande hors du MVP, AWS par exemple, reçoit mot pour mot la réponse écrite
dans [`data/out-of-scope.yaml`](data/out-of-scope.yaml). La spec
s'écrit ensuite par `celian answers --out`, qui la valide. Le skill la montre
et demande au tech lead s'il veut changer une réponse.

Vient la génération. `celian generate` rend le projet dans un dossier absent ou
vide, dont le nom ne porte que des lettres ASCII, des chiffres, `.`, `_`, `-` et
`/` ; la même règle vaut pour le dossier que reçoivent les autres skills. Si le
dossier existe déjà avec du contenu, le skill propose un autre nom plutôt
que d'écraser. `celian adr-write` pose ensuite 2, 5 ou 6 ADR dans `docs/adr/`,
selon les cibles, et l'agent y écrit le contexte et les conséquences. Le skill
enchaîne sur `check`.

`start` ne comporte pas d'étape de confirmation. Il prévient avant le premier
appel de la CLI, qui télécharge CELIAN et ses paquets Python.

### `check` : vérifier et corriger

`/celian:check <dossier>`. Le skill lance `celian check <dossier> --json` et
montre une ligne par vérification : nom, statut, durée. Avant le premier
passage, il dit en une phrase ce qui va démarrer. La table de la section
suivante donne le détail : hooks, contrôles statiques, tests qui construisent
des images, puis `task up` si le projet a la cible locale. Ce premier passage
télécharge beaucoup et peut dépasser quinze minutes.

Sur le code 1, seul un ADR échoue : l'agent corrige le texte entre les marques
et relance. La CLI compte les passages, un passage initial puis trois
corrections au plus. Sur le code 2, rien n'est à corriger dans le projet
(outil absent, moteur de conteneurs arrêté, port pris, délai dépassé) : le
skill explique et s'arrête. Sur le code 3, il s'arrête aussi et une personne
décide, qu'il s'agisse d'un défaut du blueprint, de la limite atteinte ou d'un
fichier modifié hors de la zone de l'agent. Le skill ne dit jamais le projet
prêt avant un code 0.

La seule demande d'accord porte sur la spec. Si un échec vient d'elle, l'agent
ne modifie `celian.spec.yaml` du projet qu'avec l'accord explicite du tech
lead, puis relance `celian adr-write`.

### `deliver` : premier commit et envoi

`/celian:deliver <dossier>`, lancé par le tech lead seul. `celian commit` fait
le premier commit en local, avec les hooks du projet, si le dernier `check` a
rendu `pass` pour l'arbre courant ; sinon il rend 3 et le skill renvoie vers
`check`. Le skill lit ensuite le dépôt proposé (`project.repository` dans la
spec) et vérifie que le projet n'a pas encore de remote.

Il pose alors une seule question : créer le dépôt GitHub `<compte/nom>` avec
les droits du tech lead, puis y pousser `main`. La visibilité se choisit,
privée par défaut, publique ou interne. Sur un oui, il lance `gh repo create`,
puis `git push origin main`. Sur un non, ou sur une réponse pas claire, rien
n'est créé ni envoyé : le commit reste en local, et le skill donne les deux
commandes au tech lead pour qu'il les lance quand il voudra.

Si la spec a la cible GCP, le skill renvoie au guide `gcp/README.md` du
projet, qui dit quelles ressources sont payantes et quel budget fixer d'abord.
Il ne lance aucune commande cloud.

### `update` : suivre le blueprint

`/celian:update <dossier>`, lancé par le tech lead seul, sur un projet qui a au
moins un commit et un arbre propre. `celian update` met le projet à jour vers
le commit de CELIAN que porte le plugin, jamais vers une autre référence. Sur
le code 0, le skill enchaîne sur `check`, et le tech lead committe la mise à
jour lui-même.

Sur le code 3, la mise à jour est écrite mais des conflits restent. Le skill
montre chaque fichier et peut proposer une résolution, qu'il n'applique
qu'avec l'accord du tech lead, fichier par fichier. Le tech lead committe
lui-même ; le skill relance `celian update`, qui répond `already at <sha>` et
repart de l'arbre committé, puis enchaîne sur `check`. Ce chemin a été lu dans
le code, pas essayé de bout en bout (E35-10). La CLI et le skill ne committent
rien et n'envoient rien.

## Ce que le plugin fait lancer

Les règles de permission de Claude Code voient le texte `celian check`, pas le
`task up` qu'il déclenche : autoriser `celian` revient à autoriser toute la
table fermée ci-dessous (RS-07, point 5).

### Le hook de l'entretien

Le skill `start` déclare un seul hook `PreToolUse`,
[`scripts/permit-answers.py`](scripts/permit-answers.py) (E40-10). Il accepte
sans demande deux appels, écrits exactement comme le skill les écrit :
`answers celian-answers.yaml` par le lanceur de ce plugin, avec les seules
options de l'entretien, une fois CELIAN cloné ; et l'écriture d'un fichier
`CELIAN_ANSWER_<32 hex>` neuf dans `.celian-answer-files/` du dossier courant,
un vrai dossier à toi fermé aux autres comptes, comme la CLI le crée. Il ne
décide qu'en mode `default` ou `acceptEdits`, et seulement pour un appel sans
autre champ que la commande ou le fichier. Pour tout autre appel, il n'imprime
rien, et Claude Code demande comme d'habitude : `doctor`, qui clone CELIAN la
première fois, la génération, les ADR, `check` et la livraison gardent leur
demande. Un hook de skill vaut dans une session où le skill a démarré, jusqu'à
`/clear` ou `/resume` (<https://code.claude.com/docs/en/hooks>, lu le
2026-12-09), et il ne passe pas outre une règle `deny` ou `ask`.

Sans ce hook, en mode `default`, chaque réponse coûtait une ou deux demandes,
et « don't ask again » ne servait jamais : la règle proposée porte sur la
commande exacte, dont le délimiteur change à chaque réponse. Le champ
`allowed-tools` d'un skill ne suffit pas : il ne vaut que pour le tour où le
skill démarre, et chaque réponse tapée ouvre un nouveau tour (mesuré le
2026-12-09 avec Claude Code 2.1.337).

### Les commandes de la CLI

| Commande | Skill | Ce qu'elle lance | Ce qu'elle écrit |
| --- | --- | --- | --- |
| `celian doctor` | `start` | aucun processus, recherche sur le `PATH` | rien |
| `celian answers <réponses> [--set=<question-choix>=<id-du-choix> \| --set-file <id> --delimiter <délimiteur>] --pending` | `start` | aucun processus ; avec `--set-file`, la CLI lit la réponse dans le fichier que le dernier `--pending` a nommé, puis le retire | le fichier de réponses, qui garde le délimiteur tiré ; le dossier `.celian-answer-files`, en 0700, dont il retire les fichiers restés ; imprime en JSON le délimiteur, le chemin `answer_file`, les réponses déjà données et les questions restantes |
| `celian answers <réponses> --out <spec>` | `start` | aucun processus | la spec, seulement si elle est valide |
| `celian generate <spec> <dossier>` | `start` | Git, sans réseau, et Copier dans le même processus | le projet : rendu du blueprint, `celian.spec.yaml`, `celian.lock.yaml`, dépôt Git sans commit, `.git/celian/base-tree` |
| `celian adr-write <dossier>` | `start`, `check` | aucun processus | 2, 5 ou 6 fichiers sous `docs/adr/`, en gardant le texte de l'agent |
| `celian check <dossier> --json` | `check` | `adr-check` dans le même processus, puis les entrées `hooks-agent`, `hooks`, `static`, `test` et `up` | l'index Git du projet, `.git/celian/` |
| `celian commit <dossier>` | `deliver` | Git, puis les entrées `hooks-install` et `commit` | l'index Git, deux hooks sous `.git/hooks/`, le premier commit, ses journaux |
| `celian update <dossier>` | `update` | Git, et Copier dans le même processus | les fichiers du blueprint et `celian.lock.yaml`, sans commit ; sur le code 0, `.git/celian/base-tree` et le compteur remis à zéro |

`start` ajoute `--github-account <compte>` aux appels de `answers` quand il a
lu le compte. Les options de chaque commande sont dans le
[contrat](../../specs/004-claude-code-plugin/contracts/cli-plugin.md).

### La table fermée de `toolrun.py`

En dehors de Git, la CLI ne lance que les sept entrées de
[`apps/cli/src/celian/toolrun.py`](../cli/src/celian/toolrun.py). L'argv est celui
du code ; seule l'entrée `hooks-agent` reçoit en plus une liste de chemins.

| Entrée | argv | Lancée par | Ce qu'elle démarre ou écrit | Délai |
| --- | --- | --- | --- | --- |
| `hooks` | `pre-commit run --all-files --show-diff-on-failure` | `check` | tous les hooks pre-commit du projet, sur tous ses fichiers ; au premier passage, pre-commit télécharge l'environnement des hooks. `trailing-whitespace`, `end-of-file-fixer` et `mixed-line-ending` peuvent réécrire un fichier, que `check` compte alors comme un défaut du blueprint | 900 s |
| `hooks-agent` | `pre-commit run --show-diff-on-failure --files <chemin>...` | `check`, quand l'agent a écrit des ADR | les mêmes hooks, sur les seuls ADR ; chaque chemin vient de `git status` et doit valoir `^docs/adr/[0-9A-Za-z][0-9A-Za-z._-]*\.md$` | 900 s |
| `static` | `task -x check` | `check` | les contrôles statiques du projet, couche GCP comprise, sans compte GCP ; le réseau pour `tofu init` et la base de Trivy | 1 200 s |
| `test` | `task -x test` | `check` | les tests U01 à U03 du projet, qui construisent des images | 1 800 s |
| `up` | `task -x up` | `check`, si le projet a la cible locale (`local/`) | un cluster kind et un conteneur miroir, des images publiques téléchargées, les ports 18080 et 18443 ouverts sur 127.0.0.1, `~/.kube/kind-<cluster>`, des Secrets dans le cluster, la mémoire du profil (3584 Mio en standard, 2048 Mio en lite) | 2 400 s |
| `hooks-install` | `pre-commit install --overwrite` | `commit` | `.git/hooks/pre-commit` et `.git/hooks/commit-msg`, à la place de tout hook déjà posé | 120 s |
| `commit` | `git commit -q -m "chore: generate the project from the CELIAN blueprint"` | `commit` | le premier commit, avec les hooks du projet ; seule entrée qui reçoit `SSH_AUTH_SOCK` et `GPG_AGENT_INFO`, pour un poste qui signe ses commits | 900 s |

Le premier mot de l'argv n'est jamais lancé tel quel. La CLI le cherche une
fois sur un `PATH` nettoyé, réduit aux dossiers absolus qui existent hors du
projet, et lance le chemin absolu trouvé ; un outil trouvé dans le projet est
refusé (code 2). Aucun shell n'intervient. Chaque entrée reçoit un
environnement construit depuis une liste blanche, sans `SKIP` ni variable
`GIT_*`, `TASK_*` ou `PROFILE`. À l'échéance du délai, la CLI arrête tout le
groupe de processus, SIGTERM puis SIGKILL dix secondes plus tard, et rend le
code 2 (`timeout`). Les conteneurs et le cluster appartiennent au moteur
Docker et restent en place : `task down`, que la CLI ne lance pas, revient au
tech lead.

### Les commandes que les skills lancent eux-mêmes

Ces commandes passent par l'outil Bash, donc par les règles de permission du
tech lead. Le test `tests/ci/plugin-shape-test.sh` refuse dans les skills tout
appel à `gh` autre que les deux de cette table.

| Commande | Skill | Quand |
| --- | --- | --- |
| `gh api user --jq .login` | `start` | avant l'entretien, pour proposer le compte GitHub par défaut |
| `gh repo create <compte/nom> --private --source=<dossier> --remote=origin` | `deliver` | après le oui du tech lead, avec `--public` ou `--internal` à la place de `--private` selon son choix |
| `git push origin main`, depuis `<dossier>` | `deliver` | après le oui, juste après la création du dépôt |
| `git -C <dossier> log --oneline -1` et `git -C <dossier> remote` | `deliver` | en lecture, avant la question |
| `git -C <dossier> diff -- <fichier>` | `update` | en lecture, pour montrer un conflit |
| `date +%s` | les quatre | mesure des durées |

## Ce que le plugin ne fait jamais

- Aucune commande cloud. Les skills ne nomment ni `gcloud` ni `kubectl`, et
  aucun `tofu` ou `terraform` en `apply`, `destroy`, `import` ou `plan` ;
  `tests/ci/plugin-shape-test.sh` le vérifie. Pour GCP, CELIAN écrit le code et
  le guide, et le déploiement revient au tech lead, sur son propre projet.
- Aucune création de dépôt ni aucun envoi sans le oui du tech lead. Sans
  réponse claire, c'est non.
- Jamais d'envoi forcé, jamais `--no-verify` ni variable `SKIP` : les hooks du
  projet tournent à chaque vérification et au premier commit.
- Aucun secret demandé, ni mot de passe ni jeton. `gh` et Git utilisent les
  identifiants que le tech lead a déjà configurés ; si `gh` n'est pas connecté,
  `deliver` lui demande de le connecter lui-même et s'arrête. La CLI ne
  transmet aux outils ni `GH_TOKEN` ni `GITHUB_TOKEN`.
- Aucune autre version de CELIAN que celle du plugin. Le lanceur refuse
  `--blueprint-ref`, `--catalog`, `--schema`, `--questions` et
  `--prerequisites`, abréviations comprises (E35-7).

Dans le projet, l'agent n'écrit que deux choses. D'abord le contexte et les
conséquences de chaque ADR de `docs/adr/`, entre les lignes
`<!-- celian:agent context -->` (ou `consequences`) et
`<!-- celian:agent end -->`. Ensuite la spec `celian.spec.yaml`, avec l'accord
explicite du tech lead. Pendant l'entretien, il n'écrit lui-même ni le fichier
de réponses ni la spec de travail : seule la CLI les écrit.

`celian check` compare l'arbre à celui du rendu avant de lancer quoi que ce
soit. Tout autre changement, un `.env` neuf compris, rend le code 3
(`outside_zone`), et un texte hors des marques fait échouer `adr-check`
(code 1). Le compte des corrections vit dans `.git/celian/` : un agent qui a le
shell pourrait l'effacer, et il ne protège pas plus que la consigne du skill
(E33-14).

Cette zone arrête une erreur de l'agent, pas un agent détourné. L'arbre de
référence `base-tree` et le résultat `last-check.json`, que lit `commit`, sont
des fichiers de `.git/celian/` que l'agent peut écrire : en les récrivant, un
agent détourné ferait lancer par `check` un `Taskfile.yml` modifié, ou
committer sans vérification. Autoriser `celian` ne protège donc pas plus que
les consignes des skills (S37-3, RS-07, point 5).

## Où vont les données

`${CLAUDE_PLUGIN_DATA}` est le dossier de données du plugin. Selon la
documentation, c'est `~/.claude/plugins/data/<id>/`, gardé d'une mise à jour du
plugin à l'autre, et supprimé par défaut quand on désinstalle le plugin du
dernier endroit où il est installé (RS-01). Le lanceur le crée en 0700 s'il
manque. Il refuse un chemin relatif, un lien, un dossier qui appartient à un
autre utilisateur ou que d'autres peuvent modifier. Il y garde :

- `repo/`, un clone complet de CELIAN au commit de `celian.pin` ;
- `venv/<commit>/`, un environnement Python par commit figé, marqué prêt après
  un `pip install` réussi ;
- `setup.lock`, un verrou posé le temps de l'installation.

Ce dossier de données est sous `~/.claude/`, que Claude Code range parmi ses
chemins protégés : une écriture y est demandée au tech lead en mode `default`
et `acceptEdits`, et « `permissions.allow` rules in settings files do not
pre-approve protected-path writes »
(<https://code.claude.com/docs/en/permission-modes>, lu le 2026-12-07). Seul
le lanceur y écrit, par le shell. Aucun fichier que l'agent écrit avec
l'outil Write n'y va plus (S40-1, décision du DSI du 2026-12-07) : quatre à
six invites par entretien poussaient le tech lead à ouvrir tout `~/.claude/`
pour la session, réglages compris.

Le dossier courant reçoit le fichier de réponses `celian-answers.yaml`, la
spec de travail `celian-spec.yaml` et le dossier `.celian-answer-files`. Ce
nom caché ne peut pas être celui d'un projet : un nom de projet de l'entretien
commence par une lettre minuscule. La CLI crée le dossier en 0700, ou le
referme en 0700 :
Git ne garde aucun droit de dossier, un clone le laisse ouvert. Elle refuse un
lien, un objet qui n'est pas un dossier, ou un dossier d'un autre compte. Elle
y écrit un `.gitignore` qui porte `*` quand il en manque un, même dans un
dossier créé par le plugin 0.1.x, sans suivre de lien (S41-4, S47-8). Il
reçoit le fichier d'une réponse libre, nommé d'après le délimiteur, que
l'agent écrit avec l'outil Write et que `celian answers --set-file` lit par le
descripteur du dossier puis retire (S39-2, S40-2). Chaque `--pending` retire
les fichiers restés, ceux qu'un refus avant lecture a laissés (S40-4). Ce
dossier n'entre jamais dans le projet généré : `celian generate` refuse de
l'avoir pour destination, et le projet va dans `./<nom du projet>`, un dossier
voisin. Dans le dossier de travail, `.git` et `.claude` sont des chemins
protégés, `.celian-*` non ; une écriture y est demandée en mode `default`,
permise sans invite en mode `acceptEdits`, et « a write that resolves outside
that scope isn't auto-approved » (même page) : un lien vers l'extérieur ne
passe pas sans invite. Write refuse aussi une cible qui est un lien
(<https://code.claude.com/docs/en/permissions>, lu le 2026-12-07).

Le dossier du plugin lui-même, `${CLAUDE_PLUGIN_ROOT}`, est la copie que Claude
Code range dans son cache à l'installation. Il change à chaque mise à jour du
plugin, et rien n'y est écrit (RS-01).

Un entretien interrompu reprend depuis `celian-answers.yaml`, et seules les
questions sans réponse se posent de nouveau.

Le projet généré porte sa spec `celian.spec.yaml`, son verrou
`celian.lock.yaml` (commit du blueprint, empreinte et date du catalogue), ses
ADR sous `docs/adr/`, et l'état de CELIAN sous `.git/celian/`, hors de l'arbre
suivi :

| Fichier | Contenu |
| --- | --- |
| `base-tree` | l'arbre du rendu, enregistré par `generate`, puis par chaque `update` de code 0 |
| `attempts` | le nombre de passages, un par arbre différent |
| `last-check.json` | le dernier résultat, avec l'arbre vérifié, que lit `commit` |
| `checks-left.json` | ce qu'une vérification a laissé dans l'arbre, que le passage suivant attribue au blueprint |
| `lock` | un seul `check` ou `commit` à la fois |
| `logs/<passage>-<entrée>.log` | la sortie complète de chaque outil, en 0600 dans un dossier en 0700 |

Un journal peut contenir une valeur qu'un outil a imprimée. Seule la fin
transmise à l'agent est nettoyée : séquences de contrôle retirées, identifiants
des URL masqués en `://***@`. Le journal complet reste lisible par son
propriétaire, donc par l'agent (RS-07, point 5). Hors du projet, `task up`
écrit `~/.kube/kind-<cluster>`, et pre-commit garde l'environnement des hooks
dans son cache.

## Le lanceur `scripts/celian`

Les skills lancent `scripts/celian` par son chemin, avec `bash` (étape 41).
Il vivait d'abord dans `bin/`, que Claude Code met sur le `PATH` de l'outil
Bash (RS-01), mais `claude plugin validate --strict` refuse ce dossier :
« claude.ai refuses a plugin with files in its bin/ folder, though Claude
Code loads it. To publish there, move the files to another folder and run
them by path » (Claude Code 2.1.337, le 2026-12-07). Lancé par `bash`, il ne
dépend plus du bit exécutable de sa copie dans le cache des plugins. Il
prépare la CLI au premier appel et la lance à chaque appel, dans cet ordre :

1. il lit `celian.pin`, qui doit contenir un SHA complet de 40 caractères
   hexadécimaux en minuscules ; une branche, une étiquette, un SHA court ou
   `unreleased` l'arrêtent ;
2. il clone `https://github.com/Endikk/CELIAN.git`, adresse écrite en
   constante, sans `--depth`, puis passe sur ce commit en HEAD détachée ;
3. il crée le venv par `python -I -m venv` et y installe
   `apps/cli/requirements.lock` (`cli/requirements.lock` à un commit plus
   ancien) par
   `pip install --no-input --require-hashes --only-binary :all: --no-deps` :
   chaque paquet est vérifié par son empreinte, rien n'est compilé depuis les
   sources, et aucune dépendance n'est résolue ;
4. avant chaque appel, il vérifie que le clone n'a pas bougé, fichiers que
   cache le `.gitignore` compris, puis lance `python -I -B -m celian` avec les
   arguments reçus.

Un clone modifié arrête le lanceur (code 2), y compris par un fichier ignoré :
Python charge un `.pyc` de `__pycache__/` dont l'en-tête correspond à la
source (S37-5). Il suffit de supprimer `repo/` : l'appel suivant clone de
nouveau. Ce contrôle vaut contre une dérive du clone, pas contre un processus
du même compte, qui peut modifier n'importe quel fichier de ce compte. Un
`url.<base>.insteadOf` dans la configuration Git du poste redirigerait aussi
ce clone ; l'intégrité repose alors sur le SHA complet et sur ce contrôle de
propreté (E35-4).

Le lanceur retire toute variable `GIT_*` de son environnement sauf
`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM` et `GIT_CONFIG_NOSYSTEM`, qui ne font
que choisir les fichiers de configuration du poste (miroir, proxy, autorité de
certification), et pose `GIT_TERMINAL_PROMPT=0` : un clone qui demanderait un
mot de passe échoue au lieu d'attendre (S37-5). Git exporte `GIT_DIR` et
d'autres vers ses hooks, et `GIT_CONFIG_COUNT` réécrit la configuration,
jusqu'à faire lancer une commande par `git status`. Les trois variables gardées
ont le même pouvoir : le fichier qu'elles désignent peut poser
`core.fsmonitor` lui aussi. On peut les garder parce que Git ne les pose pas
pour ses hooks : la page githooks ne les cite pas parmi les variables
exportées pour retrouver le dépôt, et `git rev-parse --local-env-vars` ne les
liste pas (<https://git-scm.com/docs/githooks>,
<https://git-scm.com/docs/git-rev-parse>, lus le 2026-12-07 ; Git 2.54.0 du
poste). Qui les pose tient déjà l'environnement de l'utilisateur. Si le lanceur
échoue à lister les variables exportées (`compgen -e`), il s'arrête avec le
code 2 au lieu de les laisser toutes passer (S39-4).

L'entrée standard appartient à la CLI : Git, Python, venv et pip lisent
`/dev/null`, pour qu'une réponse de `--set-stdin`, que le skill n'emploie plus
mais qu'une personne peut taper dans un terminal, arrive entière (S37-11). La
sortie standard appartient aussi à la CLI. Les messages du lanceur vont sur la
sortie d'erreur, préfixés par `celian:`.

Le bit exécutable du lanceur dans le cache d'installation de Claude Code n'a
jamais pu être vérifié (E35-12) ; depuis l'étape 41, `bash` lit le script et
ce bit ne compte plus. `tests/ci/plugin-bin-test.sh` lance une copie sans ce
bit.

## Codes de sortie

Toutes les commandes suivent la même convention. Le détail, commande par
commande, est dans le
[contrat](../../specs/004-claude-code-plugin/contracts/cli-plugin.md), et dans le
[README de la CLI](../cli/README.md) pour `generate` et `update`.

| Code | Sens |
| --- | --- |
| 0 | réussite |
| 1 | à corriger par l'agent ou le tech lead : spec refusée, réponse manquante, ADR en écart |
| 2 | environnement : outil absent, préalable de `task up` refusé, délai dépassé, autre exécution en cours ; c'est aussi le code de tout refus du lanceur |
| 3 | une personne doit agir : défaut du blueprint, limite de trois corrections, fichier hors zone, conflits après `update`, pas de `pass` avant `commit` |

`doctor` ne rend que 0 ou 2, et `commit` jamais 1.
