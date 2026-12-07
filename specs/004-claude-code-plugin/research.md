# Recherche : plugin Claude Code

Spec : [spec.md](spec.md). Plan : [plan.md](plan.md).

Trois recherches du 2026-12-05, en lecture seule, gardées en annexe avec leurs
sources :

| Annexe | Porteur | Sujet |
| --- | --- | --- |
| [R1](research/r1-format-plugin.md) | agent de documentation de Claude Code | format d'un plugin, distribution, évaluations |
| [R2](research/r2-cli-verifications.md) | [DEV] | distribution de la CLI, prérequis, vérifications du projet, origine d'un fichier, premier commit |
| [R3](research/r3-entretien-adr.md) | [ARCHI] | correspondance entretien et spec, hébergement, ADR du projet, hors MVP |

## RS-01. Forme du plugin et distribution

**Décision.** Le plugin vit dans `plugin/` du dépôt de CELIAN, avec
`.claude-plugin/plugin.json`, des skills sous `skills/`, un script `bin/celian`
et ses données sous `data/`. Le dépôt de CELIAN porte la place de marché
(`.claude-plugin/marketplace.json` à sa racine), avec l'entrée du plugin figée
par `sha`. Le manifeste exige la version de Claude Code par `engines`, au
moins 2.1.324, pour le SHA de place de marché.

**Raison.** R1, sections 1, 4 et 5 : `bin/` est ajouté au `PATH` de l'outil
Bash, les données se trouvent par `${CLAUDE_PLUGIN_ROOT}` écrit dans le
Markdown, et la place de marché fige un plugin par `sha`.

**Vérifié le 2026-12-07 (T016).** Pages lues le 2026-12-07, par WebFetch :
<https://code.claude.com/docs/en/plugins-reference.md> (servie comme « Plugin
manifest reference »), <https://code.claude.com/docs/en/skills.md>,
<https://code.claude.com/docs/en/plugin-marketplaces.md> (servie comme
« Create a marketplace »),
<https://code.claude.com/docs/en/plugins/marketplace-reference.md>,
<https://code.claude.com/docs/en/plugins/loading.md>,
<https://code.claude.com/docs/en/plugins/cli-reference.md> et
<https://code.claude.com/docs/en/plugins/troubleshooting.md>. Les phrases sont
citées telles que la page les donne.

| Point | Phrase de la documentation | Page |
| --- | --- | --- |
| Champs d'un skill | « All fields are optional. Only `description` is recommended so Claude knows when to use the skill. » Liste lue : `name`, `description`, `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`, `allowed-tools`, `disallowed-tools`, `model`, `effort`, `context`, `agent`, `background`, `hooks`, `paths`, `shell`, `metadata`, `license`, `compatibility`. « Claude Code ignores a field it doesn't recognize without reporting an error. » | skills |
| `name` d'un skill | « Command name shown in the `/` menu. Defaults to the directory name. » ; « In a plugin skill, `name` sets the last segment of the command and the plugin prefix stays in place. » ; « Plugin skills are namespaced as `/plugin-name:skill-name`. » | skills |
| `description` | « the combined `description` and `when_to_use` text is truncated at 1,536 characters in the skill listing » ; aucune autre limite de longueur | skills |
| `disable-model-invocation` | « Set to `true` to prevent Claude from automatically loading this skill. Use for workflows you want to trigger manually with `/name`. » | skills |
| `hooks` d'un skill | un champ du frontmatter : « Hook definitions as a YAML map keyed by event name » | skills |
| Variables dans un skill | « In a plugin skill, Claude Code substitutes `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_DATA}` in the same two places » (le Markdown du skill et les règles Bash de `allowed-tools`) | skills |
| Manifeste | « `name` is the only required key. » ; `version` : « Setting it pins the plugin to that version until you change it » ; `author` : « `name`, which is required, plus optional `email` and `url` » | plugins-reference |
| `engines` | « The Claude Code versions that the plugin works on, as a semver range under the `claude-code` key, such as `"engines": { "claude-code": ">=2.1.400" }`. Requires Claude Code v2.1.323 or later. To keep the plugin working on v2.0.15 through v2.1.75, omit `engines`. » | plugins-reference |
| `--strict` | « a `name` that isn't kebab-case, or a missing `version`, `description`, or `author`. Pass `--strict` to turn warnings into failures in CI » | plugins-reference |
| `bin/` | « Files here are on the Bash tool's `PATH` while the plugin is enabled, so Claude runs them as bare commands. claude.ai and Cowork don't install a plugin that has this directory » | plugins-reference |
| `${CLAUDE_PLUGIN_ROOT}` | « Absolute path of the plugin's installed version » ; « `${CLAUDE_PLUGIN_ROOT}` changes when the plugin updates, so don't write state there. » | plugins-reference |
| `${CLAUDE_PLUGIN_DATA}` | « `~/.claude/plugins/data/<id>/`, created on first reference and kept across plugin updates » ; « By default, Claude Code deletes the `${CLAUDE_PLUGIN_DATA}` directory when you uninstall the plugin from the last place it's installed. » | plugins-reference |
| Variables et outil Bash | « The variables aren't present in the environment of commands Claude runs through the Bash tool, in the main session or in a subagent. In skill, command, and agent content, write the `${...}` reference in the Markdown body instead, and Claude Code substitutes the path inline when it loads the content. » | plugins-reference |
| Place de marché | « `name`, `owner`, and `plugins` are required. » ; pour une entrée, « `name` and `source` are required. » | marketplace-reference |
| Source relative | « Must start with `./` » ; « A path containing `..` fails validation. » | marketplace-reference |
| `sha` d'une entrée | « `github`, `url`, and `git-subdir` sources share the `ref` and `sha` fields » ; « a full 40-character lowercase commit SHA ». Une source relative n'a pas ce champ | marketplace-reference |
| `ref` de la place de marché | « Branch, tag, or the full lowercase SHA of a commit on a branch or tag. Defaults to the repository's default branch. A SHA requires Claude Code v2.1.324 or later » | marketplace-reference |
| Cache d'installation | « Claude Code copies the plugin into `cache/<marketplace>/<plugin>/<version>/` at install and loads that copy. Files outside the plugin directory aren't copied » | loading |
| Version sans champ `version` | pour une « Relative path inside a Git-hosted marketplace » : « The commit SHA of the installed directory » | loading |
| Anciennes versions | « Claude Code writes an `.orphaned_at` marker into the previous version directory. It removes that directory in a background cleanup 14 days later » | loading |
| Dépendances Python | « install it from a hook into the persistent data directory. That includes packages that need their lifecycle scripts to build, Python dependencies » | loading |
| `claude plugin validate` | exit `0` « Validation passed », `1` « Validation failed », `2` « Unexpected error during validation » ; « from a marketplace directory, Claude Code doesn't open the skill, agent, or command files of plugins the marketplace lists in other directories [...] To find errors in those files, validate each plugin directory » | cli-reference |

Non trouvé, sur ces pages :

- ce que fait Claude Code quand sa version sort de la plage `engines` (refus à
  l'installation, plugin non chargé, message) : la page de dépannage ne cite
  `engines` que pour une plage illisible ;
- si la copie du cache garde le bit exécutable des fichiers de `bin/`, et la
  liste exacte des fichiers copiés (fichiers cachés compris) ;
- la longueur du SHA qui sert de version à une source relative ;
- si la substitution de `${CLAUDE_PLUGIN_DATA}` dans un skill crée le dossier
  (« created on first reference » ne le précise pas).

Conséquences pour l'étape 35 : l'entrée du plugin est une source relative, donc
sans `sha` ; le gel du plugin passe par le `ref` de la place de marché (SHA
complet, 2.1.324), et celui de la CLI par `plugin/celian.pin` (RS-02, E35-1).
`bin/celian` ne reçoit pas `CLAUDE_PLUGIN_DATA` de l'outil Bash : chaque skill
le lui passe, depuis la valeur que Claude Code substitue dans son texte
(E35-2). Les sous-agents n'ont pas été relus : le plugin n'en a pas à cette
étape.

## RS-02. Distribution de la CLI

**Décision.** `bin/celian` tient un clone complet de CELIAN à un SHA figé, sous
`${CLAUDE_PLUGIN_DATA}`, avec un environnement Python installé depuis
`cli/requirements.lock` avec contrôle des empreintes, puis lance
`python -m celian` comme la CI. Le SHA vient de la version du plugin : une
release de CELIAN (étiquette de release-please) se résout en SHA, que le
script compare au SHA écrit dans le plugin par le workflow de release.

**Raison.** La CLI ne marche que depuis un clone Git complet : elle lit le
schéma, le catalogue et le blueprint à côté d'elle, et l'historique pour
`update` (R2, Q1). Un paquet ou `uv tool install` n'a ni ces fichiers ni
l'historique.

**Écarté.** Paquet publié et `uv tool install` depuis Git (R2, Q1).

**Mise en œuvre (étape 35, E35-1 et E35-5).** Le SHA vit dans
`plugin/celian.pin`. Tant qu'aucune release n'existe, le fichier vaut
`unreleased` et `bin/celian` refuse de démarrer ; une PR de suite y écrit le
SHA complet d'un commit de `main`, avec la `version` de `plugin.json`. Le
lanceur n'accepte qu'un SHA complet et ne résout aucune étiquette : la
comparaison avec une release attend le workflow de release.

## RS-03. Prérequis

**Décision.** `plugin/data/prerequisites.yaml` liste les outils du parcours
complet (générer, valider, démarrer, valider GCP sans compte, pousser), avec
leur lien d'installation officiel. `celian doctor` les contrôle avant
l'entretien. Un test compare ce fichier au README de CELIAN.

**Raison.** La liste est éclatée entre plusieurs fichiers, et aucun contrôle ne
couvre tout le parcours avant l'entretien (R2, Q2).

## RS-04. Entretien

**Décision.** `plugin/data/questions.yaml` décrit huit questions, dans cet
ordre : cibles, nom, description, profil, dépôt, propriétaires, projet GCP,
région ; plus trois questions d'hébergement, affichées seulement si une brique
a deux options couvertes. `celian answers <réponses> --out <spec>` traduit les
réponses en spec, de façon déterministe. Le compte GitHub a pour valeur par
défaut celui que le skill lit par `gh api user` quand `gh` est connecté, passé à la CLI par `--github-account` ; la CLI ne lance jamais `gh` (verdict [SECU] du 2026-12-05, E31-1) ; sans compte, aucune valeur par défaut (O1).

**Raison.** R3, D1 et Q1. Licence et langue restent hors MVP (décision de Lucas
du 2026-12-05).

## RS-05. Hébergement

**Décision.** Une table de règles R0 à R4, appliquée par la CLI, donne le mode
de chaque brique et sa raison. Au MVP, aucune brique n'a deux options couvertes :
chaque brique reçoit `managed` avec la raison « seule option couverte ». Le
chemin à deux options se prouve avec un catalogue de test (décision de Lucas du
2026-12-05).

**Raison.** R3, D2 et Q2 : CloudNativePG et le chart Valkey sont `not-covered`.

## RS-06. ADR du projet

**Décision.** Un ADR par champ : cibles avec région, profil, et un par brique
dotée d'un mode d'hébergement (FR-013, O2). Soit 2 ADR pour un projet PC seul,
5 pour GCP seul, 6 pour les deux. Ils vivent dans `docs/adr/` du dépôt généré.
La CLI rend la partie factuelle tirée du catalogue ; l'agent écrit le contexte
et les conséquences. Chaque ADR porte un en-tête YAML qui nomme ses champs ;
`celian adr-check` vérifie les deux sens et que les faits sont ceux du
catalogue.

**Raison.** R3, D3 et D4.

## RS-07. Vérifications et boucle

**Décision.** `celian check <dossier> --json` lance, dans l'ordre : les hooks
du projet (`pre-commit run --all-files`), `task check` (statique et GCP sans
compte), `task test`, puis `task up` dans le profil du rendu, et `adr-check`.
Il rend un résultat par vérification. La boucle : un passage initial, puis
trois tentatives de correction au plus, compteur dans `.git/celian/`.

Codes de sortie : 0 tout passe ; 1 un fichier de l'agent échoue, l'agent
corrige ; 2 environnement (outil absent, mémoire) ; 3 une personne doit agir
(défaut du blueprint, limite atteinte, fichier hors zone modifié). Le code 3
garde le sens qu'il a pour `update`.

**Zone d'écriture de l'agent.** Juste après `generate`, l'arbre du rendu est
enregistré (`git write-tree`). L'agent n'écrit que des fichiers nouveaux sous
`docs/adr/` et, avec l'accord du tech lead, la spec. Tout autre changement rend
le code 3. Un échec des hooks, du statique, des tests ou du démarrage compte
comme un défaut du blueprint ou de l'environnement, jamais comme un fichier à
corriger par l'agent. La configuration des vérifications est hors de la zone
d'écriture, ce qui tient FR-012.

**Raison.** R2, Q3, Q4 et Q5.

**À trancher par [SECU] avant le code.** La CLI ne lance aujourd'hui que `git`,
et un test le tient. `check`, `doctor` et `commit` lancent d'autres outils
(`pre-commit`, `task`). Proposition : une liste fermée de commandes, sans shell,
sans argument venu de l'entretien.

### Verdict [SECU] du 2026-12-05

**Accepté, sous les conditions qui suivent.** La règle « la CLI ne lance que
`git` » devient « la CLI ne lance que `git` et les sept entrées d'une table
fermée ». `doctor` et `answers` ne lancent aucun processus. Sources lues le
2026-12-05 ; les chemins sous `golden/saas-b2b/` valent pour le projet rendu.

Ces commandes exécutent le code du blueprint et les hooks du projet sur le
poste du tech lead, avec ses droits et son moteur Docker. Sous Linux, le groupe
`docker` « grants root-level privileges to the user »
(<https://docs.docker.com/engine/install/linux-postinstall/>). Deux choses sont
à tenir : que la CLI ne lance rien d'autre que ce code, et que ce code n'ait pas
changé avant le lancement. La table tient la première, la zone d'écriture et
les contrôles de `.git/` tiennent la seconde contre une erreur de l'agent,
pas contre un agent détourné (précision du 2026-12-07, point 5, S37-3).

#### 1. Liste fermée

La table vit dans un seul module (`cli/src/celian/toolrun.py`, nom proposé), en
constante. Un appelant passe un identifiant d'entrée, jamais un argv.

| Entrée | Lancée par | argv exact | Raison |
| --- | --- | --- | --- |
| `hooks` | `check` | `pre-commit run --all-files --show-diff-on-failure` | La commande que joue la CI du projet (`golden/saas-b2b/.github/workflows/ci.yml:51`). Sans `--hook-stage`, le stade `manual` ne tourne pas : X01 doit le demander à part (`tests/golden/x01-standalone-copy.sh:81`). Ce stade installe Renovate depuis npm, dépendances transitives non figées (`golden/saas-b2b/.pre-commit-config.yaml:68-79`). |
| `hooks-agent` | `check`, passage de correction | `pre-commit run --show-diff-on-failure --files <chemin>...` | Rejoue les hooks sur les seuls fichiers de l'agent (R2, Q5). Chaque chemin vient de `git status` du projet, jamais des réponses, et doit valoir `^docs/adr/[0-9A-Za-z][0-9A-Za-z._-]*\.md$` : ni option, ni `..`, ni chemin absolu. Entrée facultative. |
| `static` | `check` | `task -x check` | Statique et couche GCP sans compte (FR-009). S14, S15 et S40 tournent déjà sous `env -i` avec un `HOME` jetable (`gcp/tests/static/s14-tofu-validate.sh:40`, `s15-tofu-policy.sh:279`, `s40-tofu-test.sh:43`) : aucun identifiant GCP n'y entre. |
| `test` | `check` | `task -x test` | U01 à U03 (FR-009). |
| `up` | `check`, si le rendu a `local/` | `task -x up` | Démarrage dans le profil du rendu (FR-009, D33). Aucune variable `PROFILE` : celle de l'environnement l'emporterait sur le rendu (`local/tasks/local.yml:57-61`). |
| `hooks-install` | `commit` | `pre-commit install --overwrite` | Pose `pre-commit` et `commit-msg`, que liste `default_install_hook_types` (`.pre-commit-config.yaml:6`) ; `pre-commit install` les prend « if `--hook-type` is not specified on the command line » (<https://pre-commit.com/>). `--overwrite` « Replace any existing git hooks with the pre-commit script » (même page) : un hook posé avant ne survit pas. Sans `--install-hooks`, qui installerait aussi l'environnement du stade `manual`. Sans cette entrée, `git commit` tournerait sans hooks. |
| `commit` | `commit` | `git commit -q -m "chore: generate the project from the CELIAN blueprint"` | Premier commit avec les hooks du projet (FR-014). Message constant, sans donnée de l'entretien. Le type `chore` et la longueur de l'en-tête se prouvent à T014 contre le vrai hook commitlint (R2, Q6, non vérifié). |

`-x` : « Pass through the exit code of failed commands »
(<https://taskfile.dev/docs/reference/cli>, page de Task 3.55.0). Sa présence
dans Task 3.54.0, la version que fige le projet, se prouve à T012 sur le vrai
binaire. Absente, l'entrée perd `-x` par un amendement de la table et de son
test, sans nouveau verdict.

Git passe par `gitrun.py`. Ses sous-commandes deviennent une liste fermée :
celles d'aujourd'hui (`rev-parse`, `init`, `show`, `ls-tree`, `merge-base`,
`diff`, `hash-object`, `status`), plus `add -A`, `write-tree` et `config` en
lecture (`--get`, `--get-regexp`, `--list`) pour `check` et `commit`. `git
commit` ne passe que par la table, pour en avoir l'environnement et le délai.
Une sous-commande de lecture s'ajoute à la liste du test dans la même PR ; une
sous-commande qui écrit ou qui joint le réseau demande un verdict [SECU].

Refusés, hors table :

- `task access` : il imprime les identifiants locaux (`Taskfile.yml:49-53`) et
  il est déjà refusé aux agents de CELIAN (`.claude/settings.json:73-81`) ;
- `task down`, `task app:down`, `task mirror:purge` : ils suppriment, la
  décision revient au tech lead ; `task test:e2e`, `task test:offline`,
  `task test:images` et `task reload`, hors FR-009 ;
- `pre-commit install-hooks`, `--install-hooks`, `--hook-stage manual`, et
  toute variable `SKIP` ;
- `git commit -n` et `--no-verify`, qui « Bypass the pre-commit and commit-msg
  hooks » (<https://git-scm.com/docs/git-commit>, page de Git 2.55.0, inchangée
  jusqu'à 2.56.1) ; `git push`, `fetch`, `pull`, `clone`, `remote`,
  `ls-remote`, `submodule`, `config` en écriture, et une option `-c` passée par
  un appelant ;
- tout appel à `gh` (point 3) et toute lecture de version d'outil.

`doctor` ne lance rien : `shutil.which`, sur le `PATH` nettoyé du point 2f.
Chaque `--version` a son propre comportement, à relire outil par outil, et
FR-002 ne demande que l'outil manquant et son lien. Les versions qui comptent
pour `task up` sont déjà contrôlées par son préalable
(`local/scripts/lib/preflight-checks.sh:49-57`, R2, Q2). Une lecture de version
entre par une ligne de la table et un verdict [SECU].

#### 2. Conditions

**a. Pas de shell.** Un argv en liste, jamais de chaîne. Les mots-clés
`shell`, `executable` et `preexec_fn` sont absents de l'appel. La bibliothèque
« will not implicitly choose to call a system shell »
(<https://docs.python.org/3.12/library/subprocess.html>).

**b. Aucun argument venu de l'entretien ni des réponses.** La seule partie
variable de la table est la liste de chemins de `hooks-agent`, tirée de Git et
filtrée par l'expression du point 1. Le message de commit est constant, le
profil n'est pas passé.

**c. Répertoire de travail.** Le dossier du projet, chemin absolu résolu, égal
à `git rev-parse --show-toplevel`, qui porte `celian.lock.yaml` et le
`Taskfile.yml` du rendu. Avant tout lancement, dans cet ordre :

- la comparaison à l'arbre du rendu (zone d'écriture ci-dessus) couvre les
  fichiers suivis, non suivis et ignorés ; seules échappent les sorties des
  vérifications elles-mêmes, fixées par une mesure (`.task/` au moins). Un
  `.env` neuf compte comme un fichier hors zone ;
- `git config --local --list` ne porte que des clés d'une liste blanche
  (`core.repositoryformatversion`, `core.filemode`, `core.bare`,
  `core.logallrefupdates`, `core.ignorecase`, `core.precomposeunicode`,
  `remote.*.url`, `remote.*.fetch`, `branch.*.remote`, `branch.*.merge`, liste à
  confirmer sur le vrai `git init` à T012). `core.hooksPath` peut « disable all
  hooks entirely » et `core.fsmonitor` peut nommer « the pathname of the
  "fsmonitor" hook command » (<https://git-scm.com/docs/git-config>, page de
  Git 2.56.1) ;
- `.git/hooks/` ne contient que des `*.sample`, `pre-commit` et `commit-msg`,
  contrôlé avant `check` et après `hooks-install` ; `.git/info/attributes`
  n'existe pas.

Un écart donne le code 3 sans rien lancer. Pour `commit`, un `core.hooksPath`
effectif, quelle que soit sa portée (réglage global du poste compris), donne le
code 2 : les hooks du projet ne tourneraient pas.

**d. Environnement : une liste blanche, construite de zéro.** Passées si elles
existent : `PATH` (nettoyé, point f), `HOME`, `USER`, `LOGNAME`, `TMPDIR`,
`LANG`, `LC_ALL`, `LC_CTYPE`, `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`,
`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` et leurs formes en minuscules,
`XDG_CACHE_HOME`, `PRE_COMMIT_HOME`. Posées par la CLI : `GIT_TERMINAL_PROMPT=0`,
`NO_COLOR=1`. Rien d'autre. `DOCKER_HOST` et `DOCKER_CONTEXT` restent parce que
le préalable de `task up` refuse ceux qui visent autre chose qu'une socket unix
locale (`preflight-checks.sh:245-249`). Les proxys restent pour les réseaux
d'entreprise ; leur valeur peut porter un identifiant, masqué en sortie (point g).

Une liste noire laisserait passer une variable inconnue aujourd'hui. Exemples
de ce que la liste blanche écarte :

- `BASH_ENV`, lu et exécuté par tout Bash non interactif (« uses the expanded
  value as the name of a file to read and execute »,
  <https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html>) ;
  `task` lance `bash tests/run-static.sh` ;
- `NODE_OPTIONS`, qui admet `--require` et `--import`
  (<https://nodejs.org/api/cli.html>, page de Node.js 26.14.0) : les hooks Node
  chargeraient un fichier arbitraire ;
- `SKIP`, « a comma separated list of hook ids » que pre-commit saute
  (<https://pre-commit.com/>) : FR-012 tomberait sans un mot ;
- `TASK_DRY` et les autres `TASK_*` (page de Task 3.55.0) : un `task check` à
  blanc ne lancerait aucun contrôle ;
- `GIT_*` : `GIT_DIR` posé par un hook (`gitrun.py:3-5`), et les paires
  `GIT_CONFIG_COUNT` qui « override values in configuration files »
  (<https://git-scm.com/docs/git-config>), donc aussi un `core.hooksPath=/dev/null`
  posé de l'extérieur ;
- `COPIER_*` (`copier_run.py:53-76`), `PROFILE`, `KUBECONFIG` (`task up` a son
  propre fichier, `local/scripts/lib/local-env.sh:51`) ;
- `GH_TOKEN`, `GITHUB_TOKEN`, `GOOGLE_*`, `CLOUDSDK_*`, `TF_*`, `BETTERLEAKS_*`,
  `SSH_AUTH_SOCK`, `GPG_*`, `PYTHON*`, `VIRTUAL_ENV`, `npm_config_*`, `LD_*`,
  `DYLD_*`.

**e. Délais.** Une constante par entrée, testée. Ce sont des plafonds tirés des
mesures de R2 (Q3) ; [QA] les révise à l'étape 36 avec les mesures de FR-018,
sans nouveau verdict. Seule la présence d'un délai relève de [SECU].

| Entrée | Délai | Base |
| --- | --- | --- |
| `hooks`, `hooks-agent`, `commit` | 900 s | premier passage : environnements installés par le réseau, aucune mesure |
| `static` | 1 200 s | 4 min 20 s par rendu sur le poste ; S14 seul jusqu'à 3 min 17 s |
| `test` | 1 800 s | job `unit` plafonné à 20 min en CI, aucune mesure sur le poste |
| `up` | 2 400 s | jusqu'à 940 s mesurées en standard, à froid, sur le poste en Wi-Fi |
| `hooks-install` | 120 s | écrit deux fichiers |
| appels de `gitrun.py` | 300 s | aucun délai aujourd'hui (`gitrun.py:42-49`), à poser à T013 |

À l'échéance, `subprocess.run` ne tue que l'enfant (« the child process will be
killed and waited for ») : le Bash et les outils lancés par `task`
survivraient. Le lancement se fait donc avec `start_new_session=True` (« the
setsid() system call will be made in the child process »), et l'échéance envoie
SIGTERM au groupe, puis SIGKILL dix secondes plus tard. Résultat : code 2,
raison `timeout`. Les conteneurs et le cluster appartiennent au démon Docker et
restent : le message le dit et donne `task down`, que la CLI ne lance pas.

**f. Exécutable.** Trouvé par le `PATH`, une seule fois, puis lancé par son
chemin absolu : `shutil.which(nom, path=<PATH nettoyé>)`. Le `PATH` nettoyé ne
garde que des dossiers absolus et existants, hors du dossier du projet, sans
entrée vide ni `.`. Ce même `PATH` part dans l'environnement des enfants.
Python recommande « a fully qualified path for the executable » et
`shutil.which()` pour la recherche, et rappelle que *env* peut changer le
`PATH` de la recherche sous POSIX (page citée). Un exécutable trouvé dans le
dossier du projet est refusé (code 2). Le chemin résolu figure dans le résultat
JSON. Ni chemin figé (Homebrew et Linux diffèrent), ni contrôle d'empreinte :
ce sont les outils du tech lead, installés depuis les liens de `doctor` ;
`tests/tools/install.sh` vérifie déjà les sommes de ceux qu'il installe.

**g. Sortie.** `stdin=subprocess.DEVNULL`. Sortie standard et sortie d'erreur
écrites au fil de l'eau dans `.git/celian/logs/<passage>-<entrée>.log`, dossier
en 0700, fichier en 0600, jamais dans l'arbre. `output_tail` (data-model) : les
50 dernières lignes, 8 Kio au plus, décodées en UTF-8 avec remplacement,
caractères de contrôle retirés sauf saut de ligne et tabulation, identifiants
d'URL masqués (`://***@`). Le JSON ne porte aucune valeur d'environnement. Les
commandes qui impriment un identifiant sont hors table ; `secrets.sh`, que lance
`task up`, n'imprime aucun mot de passe et S04 le vérifie
(`local/tests/static/s04-taskfile.sh:21-40`).

**h. Un seul `check` à la fois par projet**, par un verrou dans `.git/celian/` :
deux `task up` simultanés se marcheraient dessus.

#### 3. Compte GitHub par défaut : la CLI ne lance jamais `gh`

Le skill lit le compte par l'outil Bash, avant la question des propriétaires, et
seulement si `gh` est sur le `PATH` : `gh api user --jq .login`. `--jq` est une
« Query to select values from the response using jq syntax »
(<https://cli.github.com/manual/gh_api>) : la sortie ne porte que
l'identifiant. Si `gh` manque, n'est pas connecté ou échoue, la question se pose
sans valeur par défaut. Le skill montre l'identifiant comme proposition ; la
valeur confirmée entre dans le fichier de réponses comme toute réponse, et
`celian answers` la valide par le schéma (`schema/spec.schema.json:31-32`). Le
skill ne lance aucune sous-commande `gh auth`.

Raisons :

- `gh api` « Makes an authenticated HTTP request to the GitHub API » ; la
  méthode passe à `POST` « if any parameters were added », et les marqueurs
  `{owner}` se remplissent depuis le dépôt du dossier courant (même page). Un
  argv mal construit dans la CLI deviendrait une requête authentifiée, avec les
  droits du tech lead ;
- la CLI n'ouvre aucune connexion (`cli/README.md:142-145`,
  `test_no_network_module_is_imported`) ; `gh` lui en ferait ouvrir une, avec
  un identifiant ;
- lancé par l'outil Bash, l'appel se voit dans la session et passe par les
  règles de permission du tech lead ; lancé par la CLI, il se cacherait derrière
  `celian answers` ;
- le jeton ne traverse jamais la CLI : la liste blanche écarte `GH_TOKEN` et
  `GITHUB_TOKEN`, qui « takes precedence over previously stored credentials »
  (<https://cli.github.com/manual/gh_help_environment>).

À aligner par le DSI : RS-04, D31 du plan, T008 (« lecture du compte GitHub par
`gh` » dans `answers.py`) et `data-model.md`. Le marqueur `from: gh` reste dans
`questions.yaml`, mais c'est le skill qui le lit.

#### 4. Le test qui remplace « git seul »

Deux tests remplacent `test_the_only_process_the_code_starts_is_git`
(`tests/cli/test_no_cloud_no_secret.py:119-141`), dans le même fichier.

**Statique, sur l'arbre syntaxique de chaque module :**

- `subprocess` n'est importé que par `gitrun.py` et `toolrun.py` ; `pty`,
  `pexpect`, `multiprocessing`, `ctypes` et `shlex` ne le sont nulle part ;
- tout `os.system`, `os.popen`, `os.exec*`, `os.spawn*`, `os.posix_spawn*` et
  `os.fork*` est refusé, par préfixe : la liste `OS_PROCESS` d'aujourd'hui
  (ligne 32) oublie `execve`, `execvpe`, `execlp`, `posix_spawn` et `forkpty` ;
- dans `gitrun.py`, l'argv littéral commence par `"git"`, comme aujourd'hui ; le
  premier argument de chaque appel à `run_git` et `git_says_yes`, dans tous les
  modules, appartient à la liste fermée des sous-commandes, et `config` porte
  `--get`, `--get-regexp` ou `--list` ;
- dans `toolrun.py`, un seul appel de processus, dont l'argv sort de la
  constante `COMMANDS` du module ; `ast.literal_eval` de cette constante égale
  la table écrite dans le test, copie du point 1. Changer une commande change
  donc le test dans le même diff, que [SECU] relit (T020) ;
- sur cet appel, `env=`, `cwd=`, `stdin=subprocess.DEVNULL` et
  `start_new_session=True` sont présents, `shell`, `executable` et `preexec_fn`
  absents ;
- les noms refusés dans le code (`CLOUD_TOOLS`, ligne 23) gagnent `gh`.

**Dynamique, pour ce que l'arbre syntaxique ne voit pas :** de faux `task`,
`pre-commit` et `git` dans un dossier temporaire notent leur argv, leur dossier
de travail, le chemin qui les a lancés et leur environnement. L'environnement du
test porte des pièges : `SKIP`, `BASH_ENV`, `NODE_OPTIONS`, `TASK_DRY`,
`PROFILE`, `GIT_DIR`, une paire `GIT_CONFIG_COUNT` qui pose
`core.hooksPath=/dev/null`, `COPIER_SETTINGS_PATH`, `GH_TOKEN`,
`GOOGLE_APPLICATION_CREDENTIALS`, `PYTHONPATH`, et un `PATH` avec une entrée
vide et `.`. Attendus :

- argv égal à la table, dossier de travail égal au projet, lancement par un
  chemin absolu hors du projet ;
- clés d'environnement dans la liste blanche, aucun piège,
  `GIT_TERMINAL_PROMPT=0` présent ;
- une spec dont le nom et la description portent un marqueur : aucun argv ne
  le contient ;
- un faux `task` qui lance un petit-enfant puis attend : après le délai, raccourci
  par le test, aucun des deux ne survit, code 2 ;
- une sortie de 1 Mio avec une URL de proxy qui porte un identifiant et une
  séquence d'échappement :
  `output_tail` borné, identifiant masqué, séquence retirée, journal complet en
  0600 ;
- un `core.hooksPath` ou un `core.fsmonitor` dans `.git/config`, un
  `.git/hooks/post-checkout`, ou un `.env` neuf : code 3, et les faux outils ne
  notent aucun appel.

T012 ajoute, avec le vrai pre-commit, que `hooks` échoue sur un fichier en faute
juste après `generate` : les hooks ne doivent pas passer à vide sur un dépôt sans
fichier indexé (X01 indexe tout avant de les lancer, `x01-standalone-copy.sh:77`).

#### 5. Risques qui restent

- **Code du blueprint exécuté sur le poste.** `task up` crée un cluster kind et
  un conteneur miroir, tire des images publiques, ouvre 18080 et 18443 sur
  127.0.0.1, écrit `~/.kube/kind-<cluster>` et crée des Secrets ; `task test`
  construit des images. C'est attendu (FR-009). Ce qui le borne : un blueprint
  figé par SHA et passé par la matrice (principe I), la zone d'écriture
  vérifiée avant tout lancement, l'inventaire des commandes qui créent ou
  suppriment (`Taskfile.yml:6-30`, vérifié par S04).
- **La zone arrête une erreur de l'agent, pas un agent détourné.** Précision
  de [SECU] du 2026-12-07 (S37-3). `check` compare l'arbre à
  `.git/celian/base-tree`, et `commit` n'exige qu'un `last-check.json` qui
  porte `pass` et l'arbre courant. Ce sont des fichiers que l'agent peut
  écrire avec son shell. Un agent détourné qui récrit `base-tree` avec la
  sortie de `git write-tree` fait passer un `Taskfile.yml` ou un
  `.pre-commit-config.yaml` modifié pour conforme, puis `check` le lance ; un
  `last-check.json` forgé fait committer sans vérification. E33-14 le disait
  du seul compteur. Rien ne fuit de plus que ce qu'un agent qui a le shell
  peut déjà lancer, mais l'utilisateur qui n'autorise que `celian` perd la
  barrière qu'il croit avoir. Suite à instruire par [ARCHI] et [DEV], non
  faite : calculer l'arbre de référence par un rendu depuis le clone du
  plugin, plutôt que le lire dans le projet ; la spec modifiée avec l'accord
  du tech lead complique ce calcul.
- **Les règles de permission voient `celian check`, pas `task up`.** Elles
  filtrent le texte de la commande (`CLAUDE.md`, section « Garde-fous »).
  Autoriser `celian` revient à autoriser toute la table. Le skill dit en une
  phrase, avant le premier `check`, ce qui va démarrer (cluster, conteneurs,
  images, mémoire, ports) ; le README du plugin reprend la table.
- **Chaîne d'approvisionnement au premier passage.** pre-commit clone les dépôts
  de hooks figés par SHA ; un hook Node « will be installed via `npm install .` »
  (<https://pre-commit.com/>). Les dépendances transitives de markdownlint-cli2
  et de commitlint ne sont pas relues ici (non vérifié). C'est l'exposition d'un
  développeur qui lance `pre-commit install` sur le projet.
- **Réseau ouvert par les enfants.** La CLI n'ouvre rien elle-même, ses enfants
  si (hooks, registres, `tofu init`, base de Trivy). La phrase « aucune connexion
  réseau » de `cli/README.md:142-145` se réécrit à T013.
- **Restes après un délai dépassé** : conteneurs et cluster, voir le point 2e.
- **Journaux.** Le message d'erreur d'un outil peut contenir une valeur. Seule la
  fin envoyée à l'agent est filtrée ; le journal complet reste en 0600, et
  l'agent peut le lire avec ses propres outils.
- **Hooks qui corrigent des fichiers.** `trailing-whitespace`,
  `end-of-file-fixer` et `mixed-line-ending` réécrivent des fichiers du rendu
  pendant `check`. T012 doit attribuer ces changements à `blueprint`, et non à
  l'agent au passage suivant (`outside_zone`).
- **Commits signés.** Un `commit.gpgsign` du poste sans `SSH_AUTH_SOCK` ni
  `GPG_*` fait échouer `commit` (code 2). Question ouverte : passer la socket de
  l'agent SSH pour la seule entrée `commit`, ou laisser le tech lead committer
  lui-même. Tranché par le DSI le 2026-12-05 : la seule entrée `commit` reçoit `SSH_AUTH_SOCK` et `GPG_AGENT_INFO` quand ils sont définis ; aucune autre entrée ne les voit.
  Précision de [SECU] du 2026-12-07 (E34-4) : « aucune autre entrée » vaut
  pour les entrées de la table, pas pour le code qu'elles lancent. `git commit`
  lance les hooks du projet aux stades `pre-commit` et `commit-msg`, commitlint
  et ses paquets npm non relus compris, et ils héritent de `SSH_AUTH_SOCK` :
  pendant le commit, ils peuvent s'authentifier par l'agent SSH sur tout dépôt
  que ses clés ouvrent. C'est l'exposition d'un `git commit` lancé à la main
  par le tech lead, et chaque entrée tourne déjà avec les droits du compte, qui
  lisent `~/.ssh`.

## RS-08. Livraison

**Décision.** `celian commit <dossier>` fait le premier commit seulement si
`check` a rendu `pass` pour l'arbre courant, avec les hooks du projet, sans
`--no-verify`. La création du dépôt GitHub et le push passent par le skill, avec
les droits du tech lead, après sa confirmation explicite (question Q3 du PRD) ;
jamais `--force`.

**Raison.** R2, Q6 ; PRD, question Q3.

**Limite de l'essai.** Les réglages de CELIAN interdisent aux agents
`git remote add` et un push vers une URL : l'essai de bout en bout de la
livraison revient à Lucas.

## RS-09. CI du premier push

**Constat, vérifié par le DSI le 2026-12-05.** `.github/workflows/ci.yml` d'un
projet généré lance `pre-commit run --all-files` sans installer Betterleaks
(`golden/saas-b2b/.github/workflows/ci.yml`), et le hook s'arrête quand l'outil
manque (`tests/tools/betterleaks-hook.sh`). La CI du premier push serait rouge.
CELIAN ne fait jamais tourner la CI d'un rendu (E25-5).

**Décision.** Corriger le workflow rendu, puis le prouver par une partie de
matrice qui rejoue la CI d'un rendu : `pre-commit run --all-files` avec les
seuls outils que cette CI installe.

## RS-10. Durée du parcours

**Constat.** Sur le poste, le statique prend 4 à 5 minutes et `task up` 4 à
16 minutes selon le profil (R2, Q3). Un passage complet en profil standard peut
dépasser les 15 minutes du critère. FR-018 mesure chaque étape ; l'optimisation
n'entre pas dans cette spec, la GATE 6 juge.

## Points non vérifiés, avec leur porteur

| Point | Porteur | Quand |
| --- | --- | --- |
| Cache d'installation complet du plugin | [DEV] | lu le 2026-12-07 (RS-01) : le dossier du plugin est copié, rien au-dessus ; bit exécutable et fichiers cachés non trouvés |
| Champs exacts des skills et sous-agents | [DEV] | skills lus le 2026-12-07 (RS-01) ; sous-agents non relus, le plugin n'en a pas |
| Disponibilité générale de `claude plugin eval` | [QA] | sous-commande présente dans l'aide de Claude Code 2.1.322, lue le 2026-12-07 ; page de documentation non relue ; non jouable avant le pin d'un commit de `main` (E36-1) |
| Liste fermée des commandes lancées par la CLI | [SECU] | tranché le 2026-12-05 (RS-07, verdict [SECU]) |
| Option `-x` de Task 3.54.0 | [DEV] | tranché le 2026-12-05 (E33-4) |
| Clés de `.git/config` posées par `git init`, sous macOS et Linux | [DEV] | tranché le 2026-12-05 (E33-5) |
| Type `chore` et longueur d'en-tête acceptés par commitlint | [DEV] | tranché le 2026-12-07 (E34-2) |
