# R2. CLI, prérequis et vérifications du projet généré (spec 004)

[DEV], recherche en lecture seule du 2026-12-05 pour le plan de la spec 004.
Base lue : le worktree `p5/spec`, commit `6e90e1c` (spec 004 posée sur `main`
à `8dcec15`). Rien n'a été exécuté hors lecture de fichiers, `grep`, `git
count-objects` et `du`.

Convention des sources : `fichier:ligne` pour le dépôt, chemins relatifs à la
racine du worktree ; une URL est lue le 2026-12-05 sauf mention contraire. Ce
qui n'a pas pu être vérifié est marqué « non vérifié ».

Exigences de la spec visées : FR-002 (prérequis), FR-005 (traduction par la
CLI), FR-009 à FR-012 (vérifications, origine, limite, rien de désactivé),
FR-014 (premier commit et push), H2 (distribution de la CLI), H3 et H4
(décision d'arrêt, trois tentatives) ; `specs/004-claude-code-plugin/spec.md:180-191`,
`:222-224`.

---

## Q1. Distribution de la CLI

### Constat dans le code

La CLI ne fonctionne aujourd'hui que depuis un clone Git complet de CELIAN.

- Toutes les valeurs par défaut se calculent depuis l'emplacement du code :
  `REPO_ROOT = Path(__file__).resolve().parents[3]` (`cli/src/celian/validate.py:24`),
  d'où le schéma (`validate.py:25`), le catalogue (`catalog.py:26`, `:28`) et
  le blueprint (`cli.py:29`, `DEFAULT_BLUEPRINT = REPO_ROOT`).
- `generate` et `update` n'ont pas d'option pour désigner le blueprint : la
  source et `celian_root` valent toutes deux `REPO_ROOT` (`cli.py:105-106`,
  `:121`). La garde refuse toute autre source (`guards.py:51-57`, condition 3
  de l'ADR-002).
- Le blueprint se lit dans l'historique Git, pas dans l'arbre : `git show
  <sha>:copier.yml`, `git ls-tree -r <sha>` (`guards.py:78-89`), et la
  référence par défaut est `git rev-parse HEAD` du clone (`generate.py:94-96`).
  `update` exige que le commit N du projet soit connu du clone et précède N+1
  (`cli/README.md:123-127`) : un clone superficiel ne suffit pas.
- Le paquet ne déclare aucune donnée : `packages.find where = ["src"]`
  (`cli/pyproject.toml:27-28`). Schéma, catalogue et blueprint ne voyagent pas
  dans une wheel.
- Installé hors du dépôt, le paquet ne trouve ni schéma ni catalogue : écarts
  E4-8 et E1-15 (`specs/002-blueprint-spec-cli/tasks.md:440`, `:459`). La CI
  installe le paquet et doit passer `--schema` et `--catalog`
  (`.github/workflows/ci.yml:125-138`) ; elle ne peut pas lancer `generate`
  avec le paquet installé (le test n'attend que le code 2 sans argument).
- Les scripts et la matrice lancent donc la CLI par `python -m celian` avec
  `PYTHONPATH=cli/src`, pas par l'exécutable `celian` : E12-1
  (`specs/002-blueprint-spec-cli/tasks.md:663`) et
  `.github/actions/render-combination/action.yml:86-104`.
- Le verrou fige tout, avec empreintes : `uv pip compile ... --generate-hashes
  --universal --python-version 3.12 --only-binary :all:`
  (`cli/requirements.lock:1-2`), Copier 9.19.1 (`:19-22`). La CI l'installe
  par `uv pip install --require-hashes --only-binary :all: --no-deps -r
  cli/requirements.lock` avec uv 0.13.10 et Python 3.12
  (`action.yml:45-60`).
- Le README de la CLI le dit : « Le paquet n'est pas publié. Tant que la
  phase 5 ne l'a pas fait, l'installation part d'un clone du dépôt de CELIAN,
  et la commande `generate` ne rend que le blueprint de ce clone »
  (`cli/README.md:20-22`).

Conditions à tenir :

- ADR-002, condition 2 : Copier se fige dans le verrou de la CLI
  (`docs/adr/ADR-002-moteur-templates.md:45`).
- ADR-002, condition 3 : la CLI ne rend que les blueprints de CELIAN, à un SHA
  de commit, jamais une étiquette ni une branche (`ADR-002:46`).
- ADR-003, condition 1 : paquet standard, installable par pipx comme par uv,
  sans dépendance à uv, avec une voie Python hors uv et l'option
  `--no-python-downloads` ; [DEV] fixe en phase 5 le prérequis de US-001,
  « uv seul, ou Python et pipx » (`docs/adr/ADR-003-langage-cli.md:39`).
- ADR-003, condition 3 : `--exclude-newer` et `--no-build` à évaluer
  (`ADR-003:41`).

### Ce que permet un plugin Claude Code

Page <https://code.claude.com/docs/en/plugins-reference> (servie comme
« Plugin manifest reference ») :

- `bin/` : « Files here are on the Bash tool's `PATH` while the plugin is
  enabled, so Claude runs them as bare commands. » claude.ai et Cowork
  n'installent pas un plugin qui a ce dossier.
- `${CLAUDE_PLUGIN_DATA}` : `~/.claude/plugins/data/<id>/`, « created on first
  reference and kept across plugin updates », prévu pour les dépendances
  installées. `${CLAUDE_PLUGIN_ROOT}` change à chaque mise à jour.
- « The variables aren't present in the environment of commands Claude runs
  through the Bash tool » ; elles sont substituées dans le texte des skills.
- `engines.claude-code` (plage semver) demande Claude Code 2.1.323 ou plus ;
  de 2.0.15 à 2.1.75, le champ fait rejeter le manifeste.

Page <https://code.claude.com/docs/en/plugins/loading.md> :

- Un plugin de place de marché est copié dans
  `cache/<marketplace>/<plugin>/<version>/` ; « Files outside the plugin
  directory aren't copied ». La copie n'a pas d'historique Git (non dit
  explicitement, déduit : c'est une copie de fichiers).
- Les dépendances Python ne sont pas installées par Claude Code : « install
  it from a hook into the persistent data directory. That includes [...]
  Python dependencies ».
- Version d'un plugin en chemin relatif dans une place de marché Git : « The
  commit SHA of the installed directory » quand aucun `version` n'est posé.

Conséquence : copier le dépôt entier comme plugin ne suffit pas. La copie du
cache n'est pas un dépôt Git, et `generate` lit `HEAD` et le blueprint dans
l'historique.

### Options comparées

| Option | Comment le plugin trouve `celian` | Comment la version reste figée | Ce que demande le poste | Verdict |
| --- | --- | --- | --- | --- |
| A. Clone de CELIAN à un SHA + venv du verrou, lancé par un script `bin/celian` du plugin | `bin/celian` est sur le `PATH` de l'outil Bash (page plugins-reference). Il lance `<clone>/.venv/bin/python -m celian` avec `PYTHONPATH=<clone>/cli/src`, la méthode de la CI (`action.yml:86-104`) | Le plugin porte un SHA complet ; le script refuse un clone dont `HEAD` diffère, et passe `--blueprint-ref <sha>`. Le verrou à empreintes fige Copier et le reste (`requirements.lock:1-2`) | Git, Python 3.12 ou uv, le réseau au premier lancement (GitHub, PyPI). Environ 9,35 MiB d'historique (`git count-objects -vH` sur le clone local, 134 commits sur `main`, relevé du 2026-12-05) et le venv | Retenue. Marche avec le code actuel, sans changer `REPO_ROOT` |
| B. `uv tool install` depuis Git à un SHA | uv place les exécutables « in a `bin` directory in the `PATH` » (<https://docs.astral.sh/uv/guides/tools/>), `uv tool update-shell` ajoute ce dossier aux fichiers du shell (<https://docs.astral.sh/uv/concepts/tools/>) | SHA dans l'URL : la page montre `uvx --from git+https://github.com/httpie/cli@2843b87 httpie` et `uv tool install git+https://github.com/httpie/cli` ; la forme `uv tool install git+...@<sha>#subdirectory=cli` n'est montrée sur aucune page lue (non vérifié). uv résout lui-même les dépendances : `--constraints` fixe les versions (<https://docs.astral.sh/uv/reference/cli/>, section `uv tool install`), la vérification des empreintes n'y est pas décrite | uv. Rien d'autre | Écartée en l'état : la wheel n'a ni schéma, ni catalogue, ni blueprint, ni historique. `generate` sort en 2 (E4-8, E1-15). Il faudrait une option `--celian-root` vers... un clone, donc A plus un second canal |
| C. Paquet publié (PyPI) | Exécutable `celian` dans le `bin` de pipx ou de uv | Version du paquet, pas un SHA ; ADR-002 condition 3 demande un SHA de blueprint, et `update` a besoin de N et N+1 dans un historique Git | pipx ou uv, et le réseau vers PyPI | Écartée pour le MVP : même trou que B, plus une chaîne de publication à écrire et à faire relire. La CLI promet « aucune connexion réseau » (`cli/README.md:144-145`) : aller chercher le blueprint au lancement casserait cette promesse |
| D. Installation éditable depuis un clone | `uv tool install --editable <clone>/cli` : « Install the target package in editable mode » (page uv CLI). `__file__` reste dans le clone, `REPO_ROOT` tient | SHA du clone, comme A. Les dépendances sont résolues par uv, pas par le verrou à empreintes ; `--constraints cli/requirements.lock` fixe les versions, pas les empreintes | uv. La voie pipx éditable n'est pas décrite sur <https://pipx.pypa.io/stable/> (non vérifié) | Repli possible, moins sûr que A sur la chaîne d'approvisionnement |

Pourquoi les empreintes imposent deux temps dans A : pip refuse d'associer des
exigences à empreintes et un dossier local ou une URL VCS dans la même
installation (« This behaviour notably prevents the combination of hashed
requirements with local directories or VCS URLs »,
<https://pip.pypa.io/en/stable/topics/secure-installs/>). La même page
recommande `--only-binary :all:` et `--no-deps`. A n'installe pas le paquet du
tout : le verrou va dans le venv, le code se lit par `PYTHONPATH`, comme en
CI.

### Proposition de décision (Q1)

Option A. Le plugin livre `bin/celian`, un script bash court :

1. Il lit le SHA figé dans un fichier du plugin, par exemple
   `plugin/celian.pin` (40 caractères hexadécimaux).
2. Il garde un clone complet (sans `--depth`) dans un dossier de données fixe,
   par exemple `${XDG_DATA_HOME:-$HOME/.local/share}/celian/repo`, et un venv
   par SHA. `${CLAUDE_PLUGIN_DATA}` serait plus propre, mais il n'est pas
   exporté aux commandes de l'outil Bash ; un dossier fixe marche aussi hors de
   Claude Code et se documente en une ligne.
3. Au premier appel, ou quand le SHA change : `git fetch` puis `git checkout
   --detach <sha>`, vérification de `git rev-parse HEAD`, puis le venv. Avec
   uv : `uv venv --python 3.12` et `uv pip install --require-hashes
   --only-binary :all: --no-deps -r cli/requirements.lock`, la commande de la
   CI. Sans uv : `python3.12 -m venv` puis `pip install` avec les mêmes
   options. Les deux voies tiennent la condition 1 de l'ADR-003, et uv garde
   `--no-python-downloads` pour qui le veut.
4. Ensuite : `exec "$venv/bin/python" -m celian "$@"`, avec
   `PYTHONPATH="$clone/cli/src"`. Le script ajoute `--blueprint-ref <sha>` à
   `generate` et `update`.

Prérequis US-001 qui en découlent : Git, et soit uv, soit Python 3.12 avec
`venv` et `pip`. pipx n'est plus nécessaire dans cette voie.

Point à trancher au plan : le plugin ne peut pas contenir le SHA du commit
qui le contient. Le fichier `celian.pin` doit donc désigner un commit
antérieur (le commit de release), écrit par la PR de release ; un test vérifie
que le pin est un ancêtre de `HEAD` et que `cli/`, `schema/`, `catalog/`,
`blueprints/` et `copier.yml` n'ont pas bougé entre le pin et `HEAD`.

---

## Q2. Prérequis

### Listes existantes

- README de CELIAN, golden repo seulement : moteur de conteneurs (Docker
  Engine 28 ou plus sous Linux ; sous macOS aucun moteur libre validé),
  kind 0.33.0, kubectl 1.35 à 1.37, Task 3.54.0 et Git (`README.md:70-71`).
  Le README ne dit encore rien de la CLI ni du plugin (`README.md:52-64` le
  donne « à venir »).
- README de la CLI : Python 3.12 au moins, Git, Copier 9.19.1 et Jinja2 3.1.6
  tirés par le paquet (`cli/README.md:12-18`).
- README d'un projet généré : « un poste qui a Docker, kind, kubectl et
  Task » (`golden/saas-b2b/README.md:9`), renvoi à `docs/blueprint.md`.
- `golden/saas-b2b/docs/blueprint.md` :
  - outils de `task up`, avec version, licence et source : Docker Engine
    28.0.0 ou plus sous Linux, kind 0.33.0 exactement, kubectl 1.35 à 1.37,
    Task 3.54.0, Git sans version (`:55-61`) ;
  - contrôles de `task up` : moteur local joint par socket unix, `openssl` et
    `awk` sur le `PATH`, mémoire déclarée de 2048 Mio (lite) ou 3584 Mio
    (standard), ports 18080 et 18443 libres en 127.0.0.1 (`:73-81`) ;
  - outils de `task check` : Task, conftest 0.71.1, OpenTofu 1.13.9, Trivy
    0.76.2, et Betterleaks pour S38 ; `task test` demande Docker, sans SDK
    .NET ni Node.js (`:83-91`).
- `golden/saas-b2b/tests/tools/install.sh` installe, après contrôle du SHA-256
  contre `SHA256SUMS` : Task 3.54.0, conftest 0.71.1, kubeconform 0.8.0,
  OpenTofu 1.13.9, Trivy 0.76.2, kubectl 1.36.6, Betterleaks 1.10.1, cosign
  3.1.4 et Kustomize 5.4.2 (`install.sh:59-80`). Sans argument, les six
  premiers de l'usage (`:8-9`) ; kind et kubectl seulement en CI, Linux amd64
  (`:10-12`).
- `golden/saas-b2b/local/scripts/lib/preflight-checks.sh` porte les valeurs que
  `task up` vérifie : `KIND_VERSION="0.33.0"` (`:49`), écart de mineure de
  kubectl (`:54`), Docker Engine 28.0.0 sous Linux (`:57`), mémoire (`:66`,
  `:70`), délai de `docker info` de 10 s (`:76`).
- Outils que les contrôles statiques cherchent par `command -v` : conftest
  (12 scripts), kubectl (8), `sha256sum` (5), tofu (3), docker, cosign,
  betterleaks, git (relevé `grep` sur `tests/static`, `local/tests/static`,
  `gcp/tests/static`, `local/tests/preflight`, `tests/unit`).
- Hooks du projet : pre-commit (la CI fige 4.7.0,
  `golden/saas-b2b/.github/workflows/ci.yml:17-18`), Betterleaks sur le `PATH`
  pour le hook local (`.pre-commit-config.yaml:45-51`). Les hooks Node
  (markdownlint, commitlint) n'ont pas besoin de Node sur le poste : « node
  hooks work without any system-level dependencies » (<https://pre-commit.com/>).
  pre-commit installe les environnements des hooks par le réseau
  (`tests/golden/x01-standalone-copy.sh:17-19`).

### Parcours complet

| Étape | Outils | Source |
| --- | --- | --- |
| Lancer le plugin | Claude Code ; `engines` n'est lu qu'à partir de 2.1.323. Le poste de développement tournait en 2.1.322 le 2026-11-15 | plugins-reference ; `CLAUDE.md`, section « Plugins du projet » |
| Installer et lancer la CLI (option A) | Git ; uv, ou Python 3.12 avec `venv` et `pip` ; réseau vers GitHub et PyPI au premier lancement | `cli/pyproject.toml:10`, `action.yml:54-60` |
| `celian validate`, `celian generate` | Python 3.12, Copier, Jinja2 (dans le venv), Git | `environment.py:14-16`, `cli/README.md:12-18` |
| `task check` (statique et GCP sans compte) | Task, conftest, OpenTofu, Trivy, kubeconform, Kustomize, kubectl, Betterleaks, `sha256sum` ; réseau pour `tofu init` (S14) | `blueprint.md:83-91`, `install.sh:8-9`, `gcp/tests/static/s14-tofu-validate.sh:17` |
| `task test` | Docker, conftest | `Taskfile.yml:80-89`, `blueprint.md:85` |
| `task up` | moteur de conteneurs local, kind 0.33.0, kubectl 1.35 à 1.37, Task, `openssl`, `awk`, mémoire, ports ; réseau au premier démarrage | `blueprint.md:55-81` |
| Premier commit | Git avec une identité, pre-commit, Betterleaks, réseau au premier passage des hooks | `x01-standalone-copy.sh:63-78` |
| Push | Git et les identifiants du tech lead pour son dépôt distant ; ni `gh` ni compte GCP | FR-014, FR-015 |

Pour une cible `gcp` seule, `task up` et ses outils sortent du parcours : le
rendu n'a pas de couche `local` (`copier.yml`, dossier conditionnel
`{% if 'local' in targets %}local{% endif %}`).

L'identité Git pour le commit est un comportement de Git que je n'ai pas relu
à sa source (non vérifié) ; X01 la pose explicitement
(`x01-standalone-copy.sh:64-66`).

### Contrôles existants réutilisables

- `celian.environment.problems()` : Python, Copier, Jinja2 sous leur plancher,
  une ligne par problème (`cli/src/celian/environment.py:32-44`). Ne couvre que
  la CLI.
- `local/scripts/preflight.sh` du projet généré : moteur, kind, kubectl,
  `openssl` et `awk`, version du moteur, profil, ports (`preflight-checks.sh:553-563`).
  Il s'arrête au premier refus, une phrase sur la sortie d'erreur, code 1
  (`preflight.sh:13-16`). Il n'existe qu'après la génération et qu'avec la
  cible `local`. Il reste la bonne source pour le détail de `task up`.
- `scripts/ci/boot-render.sh` vérifie la présence de `task kubectl kind docker
  curl` (`:43`, `:102`), côté CELIAN et CI seulement.
- `tests/tools/install.sh` installe et vérifie les sommes, sans rien
  contrôler sur le poste.

Aucun contrôle ne couvre tout le parcours avant l'entretien.

### Proposition de décision (Q2)

1. Une seule liste, en données versionnées : `plugin/prerequisites.yaml`, une
   entrée par outil avec son nom, la contrainte de version, la commande de
   lecture de version, le lien d'installation officiel et les étapes qui
   l'utilisent (`generate`, `check`, `test`, `up`, `commit`, `push`).
2. Le script `bin/celian` vérifie lui-même Git et Python ou uv, puisqu'il en a
   besoin pour démarrer la CLI.
3. Une commande `celian doctor [--json] [--targets local,gcp]` lit la liste et
   rend un résultat par outil ; code 0 si tout y est, code 2 sinon (sens de
   D9 : l'environnement refuse). La présence se lit par `shutil.which`, sans
   processus. La version demande de lancer l'outil, donc une décision [SECU]
   (voir le risque 1).
4. Un test compare la section « Prérequis » du README de CELIAN à cette liste
   (US-001, scénario 3). La section du README peut être rendue depuis le
   fichier, comme le golden depuis le blueprint.
5. Pour Task, conftest, OpenTofu, Trivy, kubeconform, Kustomize et
   Betterleaks, le lien d'installation peut être `tests/tools/install.sh` du
   projet généré, qui vérifie les sommes, plutôt que la page de chaque outil.

---

## Q3. Vérifications d'un projet généré

Aucune tâche n'attend une réponse : aucun `prompt:` ni `read -p` dans
`Taskfile.yml`, `local/tasks/`, `gcp/tasks/`, `local/scripts/` et
`tests/unit/` (`grep` du 2026-12-05). Task saute de lui-même les invites hors
terminal (« Task automatically detects non-TTY environments [...] and skips
prompts », <https://taskfile.dev/docs/reference/cli>). Par Task, un échec de
commande rend 201, et `-x, --exit-code` « Pass through the exit code of failed
commands » (même page, qui décrit la version courante de Task, pas 3.54.0 en
propre : à revérifier sur 3.54.0).

| Vérification | Commande sans interaction | Ce qu'elle rend | Durée mesurée |
| --- | --- | --- | --- |
| Contrôles statiques | `task check`, soit `bash tests/run-static.sh` (`Taskfile.yml:75-78`) | Une ligne par contrôle : `ok    S05  <script>`, `FAIL  S05  <script>` ou `skip ...`, puis les lignes de l'échec préfixées `[S05 \| <exigences>]` (`run-static.sh:84-101`). Fin : code 1 et `N failure(s); N control(s) run.` sur la sortie d'erreur, ou code 0 et `All N control(s) passed.` (`:194-200`) | Matrice CI, partie statique avec rendu et tests de la combinaison : 213 à 547 s (`specs/003-validation-pipeline/matrix-timing.md:19-23`). Poste : `run-static.sh` sur les cinq rendus en 21 min 46 s, soit environ 4 min 20 s par rendu (`specs/003-validation-pipeline/tasks.md:154`) |
| Couche GCP sans compte | Comprise dans `task check` par `gcp/tests/static` (`run-static.sh:45`, `Taskfile.yml:38-41`). À part : `task gcp:validate` (S14, `tofu fmt`, `init` sur le verrou, `validate`), `task gcp:test` (S40, `tofu test` sur providers simulés), `task gcp:policy` et `task gcp:scan` (S15, conftest et Trivy) (`gcp/tasks/gcp.yml:15-33`) | Même format, contrôles S10, S14, S15, S16, S31, S33, S40. S14 tourne sous `env -i`, `HOME` jetable, aucun identifiant (`s14-tofu-validate.sh:12-17`, `:37-41`) | S14 seul : 3 min 17 s un jour où le registre d'OpenTofu répondait mal, après deux échecs par délai (`specs/001-golden-repo-saas-b2b/tasks.md:346`). Partie `gcp-only` de la matrice : 213 à 266 s, rendu compris |
| Tests | `task test` : U03 (conftest), U01 (`docker build` de l'étage de test de l'API), U02 (même chose pour le front) (`Taskfile.yml:80-89`, `tests/unit/u01-api.sh:5-8`) | Sortie libre de `docker build` et des outils de test, aucun format commun. Code non nul à l'échec. Que Task s'arrête à la première commande en échec est non vérifié dans sa documentation | Aucune mesure sur le poste. Job `unit` plafonné à 20 min (`golden/saas-b2b/.github/workflows/checks.yml:46-49`) |
| Démarrage local | `task up`, sans `PROFILE` : le rendu prend son profil. `PROFILE=standard` est refusé sur un rendu lite (`blueprints/saas-b2b/{% if 'local' in targets %}local{% endif %}/scripts/lib/preflight-checks.sh:176-177`) | `Step <nom>: <n> s.` par étape, puis `Total: <n> s.` (`local/scripts/steps.sh:6-10`, `local/tasks/local.yml:72-98`), puis `Front:` et `API:` (`docs/blueprint.md:133-138`). Un refus préalable est une phrase, code 1 (`preflight.sh:13-16`) ; une attente de pod nomme l'étape, l'image et le registre (`blueprint.md:129`). L'étape en échec n'imprime pas sa ligne `Step` | CI, à froid : lite 111 à 117 s, standard 189 à 206 s (`specs/003-validation-pipeline/research/r1-demarrage.md:251-256`). Poste en Wi-Fi, à froid : lite 225 et 262 s, standard 813 et 940 s ; à chaud 54 à 88 s (`blueprint.md:127`, `README.md:100-103`) |
| Hooks, ce que la CI du premier push joue | `pre-commit run --all-files --show-diff-on-failure` (`golden/saas-b2b/.github/workflows/ci.yml:50-51`, `x01-standalone-copy.sh:78`) | Code non nul quand un hook échoue ou modifie un fichier. Format par hook non relu dans la documentation (non vérifié) | Aucune mesure. Le premier passage installe les environnements par le réseau |

Le contrôle `boot-render.sh` de la matrice ajoute après `task up` la
vérification des pods et de `/api/healthz`, puis `task down`
(`scripts/ci/boot-render.sh:8-18`). Il vit dans CELIAN et démonte tout : pour
le tech lead, l'environnement démarré est le livrable, donc pas de `task down`
à la fin.

Ordre de grandeur du parcours de vérification sur le poste de développement :
4 à 5 min de statique, `task test` inconnu, 4 à 16 min de `task up` selon le
profil. Avec trois passages complets, le critère des 15 minutes ne tient pas
(R-04, `docs/risques.md:144-148`). D'où la règle de Q4, qui évite de rejouer
ce que l'agent ne peut pas avoir cassé.

### Proposition de décision (Q3)

La CLI lance cinq vérifications, toujours les mêmes pour une combinaison de
cibles donnée, déduites du rendu (présence de `local/` et `gcp/`) et jamais
d'une option : `hooks`, `static`, `gcp` (lu dans la sortie de `task check`,
sans le rejouer), `test`, `up`. Chaque résultat porte sa commande, son code,
sa durée (FR-018) et le chemin de son journal complet.

---

## Q4. Origine d'un fichier en échec (FR-010)

### Ce que dit l'inventaire

- `owner` vaut `project` ou `blueprint` : `project` est gardé par
  `_skip_if_exists` après la première génération, `blueprint` est tenu à jour
  par le blueprint (`blueprints/saas-b2b-inventory.yaml:14-15`). 11 entrées
  `owner: project` et 130 `owner: blueprint` (`grep -c`, 2026-12-05).
- `_skip_if_exists` de `copier.yml:12-31` est la liste des fichiers du projet,
  la même que l'inventaire, et un test l'impose
  (`tests/blueprint/test_ownership_lists.py:1-8`).
- Les fichiers `project` : `README.md` (`inventory:145-148`),
  `celian.spec.yaml` (`:166-169`), `.github/CODEOWNERS` (`:115-118`), les
  valeurs de `gcp/k8s/values/` (`:236-254`), `security/scan-exceptions.yaml`
  (`:810-812`) et tout `src/**` (`:1076-1080`).
- `celian.lock.yaml` et `.copier-answers.yml` sont listés à part, `owner:
  blueprint` (`:1216-1226`).
- L'inventaire décrit le golden, rendu `both-standard`, plus les fichiers
  propres au rendu. Il ne liste pas directement les fichiers d'une autre
  combinaison.

`owner` répond à une autre question : qui garde le fichier lors d'un `copier
update`. Il ne dit pas qui l'a écrit. `src/**` est `project`, mais c'est
l'exemple du blueprint, que l'agent ne touche pas (Q7 du 15/11/2026, rappelé
par `CLAUDE.md`). `security/scan-exceptions.yaml` est `project`, et une ligne
ajoutée par l'agent ferait taire un constat de Trivy : c'est exactement ce que
FR-012 interdit. Se servir de `owner: project` comme liste d'écriture de
l'agent serait donc dangereux.

### Règle proposée

1. Liste d'écriture de l'agent, constante dans la CLI et testée : les
   nouveaux fichiers sous `docs/adr/`, et rien d'autre. Les textes propres au
   projet qui vont dans `README.md` sont rendus par la CLI depuis les réponses
   (FR-005), pas par l'agent. Une spec changée avec l'accord du tech lead
   passe par une nouvelle génération, pas par une retouche.
2. Repère du rendu : juste après `generate`, la CLI enregistre l'arbre du
   rendu, `git add -A` puis `git write-tree` sous un index temporaire
   (`GIT_INDEX_FILE`), et garde le SHA de l'arbre dans `.git/celian/`. Rien
   n'est committé, l'index du tech lead n'est pas touché, et le seul processus
   reste `git` (`cli/README.md:144-145`).
3. Classement d'un chemin, par `git diff --name-status <arbre>` contre l'arbre
   de travail :
   - absent du rendu et dans la liste d'écriture : écrit par l'agent,
     corrigeable ;
   - présent dans le rendu et inchangé : vient du blueprint, jamais modifié ;
   - tout autre changement (fichier du rendu modifié ou supprimé, fichier
     nouveau hors de `docs/adr/`) : refus, code 3, avant toute vérification.
     C'est aussi la preuve de FR-012 : la configuration des vérifications
     (`Taskfile.yml`, `tests/`, `policy/`, `.pre-commit-config.yaml`,
     `.github/workflows/`, `security/`) est hors de la liste d'écriture.
4. Attribution d'un échec :
   - les vérifications qui ne lisent que les fichiers de l'agent
     (`pre-commit run --files <fichiers de l'agent>`, le test de
     correspondance des ADR de FR-013) donnent un échec corrigeable ;
   - tout échec de `static`, `gcp`, `test` ou `up` est un défaut du blueprint
     ou de l'environnement, puisque l'agent n'a rien pu changer de ce qu'ils
     lisent. Aucune correction, la boucle s'arrête.
   - À vérifier au plan : qu'aucun contrôle de `tests/run-static.sh` ne lit
     `docs/adr/`. S18 lit `README.md` (`specs/002-blueprint-spec-cli/tasks.md:579`),
     ce qui est une raison de plus pour que l'agent n'écrive pas le README.

Si le plan garde le README parmi les fichiers de l'agent, la seule règle sûre
est une ligne de base : jouer `task check` sur une copie du rendu (`git
archive <arbre>`) avant que l'agent n'écrive, puis attribuer à l'agent un
échec qui n'était pas dans la ligne de base. Coût : un passage statique de
plus, environ 4 à 5 min, qui peut tourner pendant la rédaction des ADR puisque
la copie est à part.

---

## Q5. Limite de tentatives et décision d'arrêt (FR-011, H3, H4)

### Contraintes du code actuel

- Trois commandes et pas une de plus, verrouillées par un test
  (`tests/cli/test_packaging.py:100-104`, `cli.py:28`).
- « Le seul processus lancé est `git` » (`cli/README.md:144-145`), tenu par
  `test_the_only_process_the_code_starts_is_git`
  (`tests/cli/test_no_cloud_no_secret.py:119`) ; aucun nom d'outil cloud dans
  les chaînes du code, `tofu`, `terraform`, `gcloud`, `kubectl` ou `docker`
  (`:23`, `:75-89`).
- Codes : 0 fait, 1 spec refusée, 2 environnement (D9), 3 réservé à `update`
  pour « mise à jour écrite, conflits à résoudre » (`exitcodes.py:1-13`,
  `update.py:15-17`).

Une commande qui lance `task` ou `pre-commit` casse le deuxième invariant. Il
faut l'amender, avec une relecture [SECU] : liste fermée d'argv exacts, sans
shell, dans un seul module, et le test garde la règle « git seulement » pour
tous les autres modules. `task check` lance `tofu` et `task up` lance
`docker` et `kind` : ce ne sont pas des actions cloud, mais la phrase du
README change.

### Commande proposée

```text
celian check <dossier> [--json]
```

- Lit `celian.lock.yaml` et l'arbre du rendu gardé par `generate` ; refuse un
  dossier qui n'est pas un rendu (code 2).
- Compare l'arbre de travail au rendu (Q4) ; un changement hors de la liste
  d'écriture donne le code 3, sans rien lancer.
- Lance dans l'ordre : `pre-commit run --files <fichiers de l'agent>` et le
  contrôle des ADR, puis, seulement si ces deux passent, `task -x check`,
  `task -x test` et `task -x up` (sans `PROFILE`). Un échec sur les fichiers
  de l'agent rend la main tout de suite : inutile d'attendre `task up` pour un
  ADR mal formé.
- Rejoue tout à chaque appel, sauf ce qui est déjà passé pour le même arbre
  hors `docs/adr/` (même SHA d'arbre) : le résultat est repris et marqué
  `reused: true`. US-003 scénario 2 dit « relance toutes les vérifications » :
  cette reprise est un écart à faire valider par le DSI, justifié par les
  15 minutes.
- Compte les tentatives dans `.git/celian/check-state.json` : jamais committé,
  jamais poussé, lié au dépôt. Une tentative est un appel qui suit une
  modification des fichiers de l'agent. `MAX_ATTEMPTS = 3`, constante du code,
  testée, sans option pour la changer ni la remettre à zéro. Seule une
  nouvelle génération repart de zéro.
- Écrit le journal complet de chaque vérification dans `.git/celian/logs/`,
  et un résumé lisible sur la sortie d'erreur.

Codes de sortie, dans le sens de D9 et du code 3 de `update` (3 = une
personne doit agir) :

| Code | Décision | Sens |
| --- | --- | --- |
| 0 | `pass` | Tout passe ; le SHA de l'arbre validé est noté, `commit` s'en sert |
| 1 | `retry` | Échec limité aux fichiers de l'agent, tentatives restantes. Comme le 1 de D9 : l'entrée est refusée, on la corrige |
| 2 | `stop-environment` | Outil absent, moteur trop petit ou ports pris (refus de `preflight.sh`), réseau, dossier qui n'est pas un rendu, mauvais appel |
| 3 | `stop-blueprint`, `stop-limit` ou `stop-tampered` | Défaut du blueprint, limite atteinte, ou fichier hors liste modifié. L'agent ne corrige plus rien |

Sortie `--json` sur la sortie standard, un seul objet :

```json
{
  "schema": 1,
  "project": "/chemin/absolu",
  "blueprint_sha": "<40 hex>",
  "render_tree": "<40 hex>",
  "attempt": 2,
  "max_attempts": 3,
  "decision": "retry",
  "agent_files": ["docs/adr/0003-cache.md"],
  "outside_allowlist": [],
  "checks": [
    {
      "id": "hooks",
      "argv": ["pre-commit", "run", "--files", "docs/adr/0003-cache.md"],
      "exit_code": 1,
      "status": "fail",
      "origin": "agent",
      "duration_s": 12.4,
      "reused": false,
      "log": ".git/celian/logs/2-hooks.log",
      "findings": [{"control": "markdownlint-cli2", "file": "docs/adr/0003-cache.md", "message": "..."}]
    },
    {"id": "static", "status": "skipped", "reason": "a check on the agent files failed"}
  ]
}
```

Les `findings` de `static` et `gcp` se lisent dans les lignes `FAIL` et
`[ID | ...]` de `run-static.sh`, dont le format est stable et commenté
(`run-static.sh:76-102`). Ceux de `test` et `up` restent du texte brut, avec
la dernière ligne `Step` pour situer l'étape.

Cas limite à traiter au plan : un échec de S14 quand le registre d'OpenTofu ne
répond pas. S14 a besoin du réseau (`s14-tofu-validate.sh:17`) mais ne porte
pas l'en-tête `# network: yes` que `run-static.sh` sait sauter
(`run-static.sh:23-26`, `:84-88`). Avec la règle de Q4, cet échec part en
`stop-blueprint` alors qu'il relève de l'environnement. Piste : reconnaître le
message de délai de `tofu init`, ou ajouter l'en-tête `network` à S14, sujet
[OPS].

Question ouverte sur H4 : « trois tentatives » veut-il dire trois passages au
total, ou un passage puis trois corrections ? Je propose trois passages au
total : avec la règle de Q4, une correction ne rejoue que les contrôles des
fichiers de l'agent, quelques secondes.

---

## Q6. Premier commit et push (FR-014)

### Ce que le projet généré porte déjà

- `.pre-commit-config.yaml` avec `default_install_hook_types: [pre-commit,
  commit-msg]` (`golden/saas-b2b/.pre-commit-config.yaml:6`), commitlint au
  stade `commit-msg` (`:81-92`), Betterleaks en hook local (`:45-51`),
  `no-em-dash` (`:94-103`).
- `.commitlintrc.yaml` étend `@commitlint/config-conventional`
  (`golden/saas-b2b/.commitlintrc.yaml:4-5`).
- `generate` laisse un dépôt Git initialisé sur `main`, sans commit
  (`generate.py:142`, `cli/README.md:87`), et la CLI ne committe rien
  (`cli/README.md:147`).
- Les hooks ne sont pas posés dans `.git/hooks` tant que personne ne lance
  `pre-commit install` (`docs/blueprint.md:360`).
- Le contrôle X01 joue déjà la séquence complète sur une copie du golden :
  `git init`, identité, `pre-commit install`, vérification des deux hooks
  posés, `git add -A`, `pre-commit run --all-files`, refus d'un message hors
  Conventional Commits, puis `git commit -q -m "feat: add the first note"`
  sans `--no-verify` (`tests/golden/x01-standalone-copy.sh:63-103`). Il tourne
  en CI sur le seul rendu `both-standard`.

### Premier commit conforme, sans `--no-verify`

1. `pre-commit install` dans le dépôt rendu (lancé par le plugin, pas par la
   CLI : ce n'est pas `git`).
2. `celian commit <dossier>` : refuse si le dernier `celian check` n'a pas
   rendu `pass` pour l'arbre courant (FR-011 : rien n'est livré avec une
   vérification en échec), puis `git add -A` et `git commit -m <message>`. Les
   hooks tournent par Git. Un test vérifie que l'argv ne contient jamais
   `--no-verify` ni `-n`.
3. Message fixe et testé, par exemple `chore: generate <nom> from the CELIAN
   saas-b2b blueprint`, avec le SHA du blueprint dans le corps. Que `chore`
   figure dans la liste de types de `@commitlint/config-conventional`, et la
   longueur maximale de l'en-tête, sont à lire à la source de commitlint
   (non vérifié ici). X01 prouve seulement `feat:`.
4. Un hook qui échoue ou modifie un fichier au commit est un défaut du
   blueprint (le rendu a déjà passé `hooks` dans `check`) : CELIAN le dit et
   garde l'arbre tel quel.

### Pousser vers un dépôt confirmé, sans jamais le créer

- Le plugin demande l'URL, l'affiche, et attend une confirmation explicite du
  tech lead. Sans confirmation : aucun push, et la commande à lancer est
  donnée (US-005, scénario 2).
- Sonde avant tout : `GIT_TERMINAL_PROMPT=0 git ls-remote <url>`, la même
  sonde que l'ADR-023 pour un dépôt sans identifiant
  (`docs/adr/ADR-023-ci-projet-genere.md:52`). Échec : dépôt absent ou droits
  manquants, CELIAN le dit, garde le commit local, et renvoie à la création du
  dépôt par le tech lead lui-même. Des références présentes : refus, puisqu'il
  faudrait forcer ou fusionner.
- Puis `git remote add origin <url>` et `git push -u origin main`. Jamais
  `--force`, jamais `gh repo create` ni appel à l'API de GitHub.
- Un hook `PreToolUse` du plugin sur l'outil Bash peut refuser `gh repo
  create`, `git push --force`, `--no-verify`, `tofu apply` et `gcloud` : un
  filet de plus pour SC-008. Les hooks d'un plugin sont documentés dans
  plugins-reference, section `hooks`.

---

## Risques et questions ouvertes

1. **Invariant « git seulement » de la CLI.** `celian check`, `celian doctor`
   (versions) et `celian commit` sortent du contrat actuel
   (`cli/README.md:142-147`, `test_no_cloud_no_secret.py:23`, `:119`) et du
   test des trois commandes (`test_packaging.py:100-104`). Décision [SECU] et
   [ARCHI] à prendre au plan, avant le code. L'autre voie, un script bash du
   plugin, sort la décision d'arrêt de la CLI et contredit H3.
2. **CI du premier push probablement rouge.** Le workflow `ci.yml` du projet
   généré lance tous les hooks (`golden/saas-b2b/.github/workflows/ci.yml:50-51`)
   sans installer Betterleaks, alors que celui de CELIAN l'installe avant
   (`.github/workflows/ci.yml:53-59`), et le hook s'arrête sans le binaire
   (`golden/saas-b2b/tests/tools/betterleaks-hook.sh:44-45`). Constat de
   lecture, non exécuté. Aucun projet généré n'a encore tourné sa CI sur
   GitHub (`ADR-023:80`). À confirmer par [OPS] ou [QA], puis à corriger dans
   le blueprint : c'est le critère « CI du premier push verte ».
3. **15 minutes.** `task up` en standard à froid prend 813 à 940 s sur le
   poste (`blueprint.md:127`) ; avec le statique et `task test`, un seul
   passage complet dépasse déjà le critère. La règle de Q4 et la reprise par
   SHA d'arbre de Q5 limitent les passages complets à un.
4. **FR-009 dit « profil standard ».** Un rendu lite refuse `PROFILE=standard`
   (`preflight-checks.sh:176-177` du blueprint), et un moteur sous 3584 Mio
   aussi. Proposition : démarrer dans le profil de la spec. Question au [PO].
5. **Python du venv.** Le verrou est compilé pour 3.12
   (`requirements.lock:2`) et la CI n'utilise que 3.12 (`action.yml:56-57`).
   Un Python 3.13 ou 3.14 du poste n'est pas couvert : figer 3.12 pour le venv.
6. **SHA figé dans le plugin.** Le plugin ne peut pas porter le SHA de son
   propre commit (Q1) : le mécanisme de release est à fixer.
7. **Essai de bout en bout de FR-014.** Les réglages de CELIAN refusent aux
   agents `git remote add` et `git push` vers une URL
   (`.claude/settings.json:63-67` du dépôt principal). L'essai vers un dépôt de
   test confirmé revient à Lucas ou à un job de CI dédié.
8. **Identité Git de Copier.** La CLI vide les variables `GIT_*` et pointe
   `GIT_CONFIG_GLOBAL` vers `/dev/null` pour les appels Git de Copier
   (`git_context.py:64`, `:78-81`) ; les tests posent toujours une identité
   (`tests/cli/conftest.py:30-33`). Le comportement de `update` sur un poste
   sans identité n'est couvert par aucun test (non vérifié).
9. **Combinaisons et hooks.** Seul le rendu `both-standard` passe tous ses
   hooks dans X01 ; les quatre autres ne passent que shellcheck
   (`specs/003-validation-pipeline/tasks.md:154`, T038). La vérification
   `hooks` de `celian check` le découvrira chez l'utilisateur si rien ne le
   couvre en CI avant.
