# celian, la CLI

Dix commandes : `validate` vérifie une spec de projet, `generate` rend un
projet depuis le blueprint, `update` met un projet généré à jour vers un commit
plus récent du blueprint, `doctor` cherche sur le `PATH` les outils du parcours
complet, `answers` traduit les réponses de l'entretien en spec, `adr-write`
écrit la partie factuelle des ADR du projet, `adr-check` les vérifie, `check`
lance les vérifications d'un projet généré, `commit` y fait le premier commit
une fois ces vérifications passées, et `web` sert tout ce parcours dans une
page locale. Le nom de l'exécutable et des commandes est
provisoire, les noms définitifs se fixent en phase 5 (ADR-003).

Contrats complets : [contracts/cli.md](../../specs/002-blueprint-spec-cli/contracts/cli.md),
[contracts/cli-update.md](../../specs/003-validation-pipeline/contracts/cli-update.md)
pour `update`, et [contracts/cli-plugin.md](../../specs/004-claude-code-plugin/contracts/cli-plugin.md)
pour `doctor`, `answers`, `adr-write`, `adr-check`, `check` et `commit`.

## Prérequis

- Python 3.12 au moins (`requires-python` de `pyproject.toml`). Les versions
  plus anciennes sont refusées au démarrage, code 2.
- Git, pour l'initialisation du dépôt généré et pour la lecture du blueprint.
- Copier à partir de 9.19.1 et Jinja2 à partir de 3.1.6 : le paquet les tire,
  la CLI refuse de démarrer en dessous (ADR-002, condition 1).

Le paquet n'est pas publié, et ne le sera pas pendant le MVP (option C de
[r2-cli-verifications.md](../../specs/004-claude-code-plugin/research/r2-cli-verifications.md)) :
l'installation part d'un clone complet du dépôt de CELIAN, et la commande
`generate` ne rend que le blueprint de ce clone.

## Installation

Depuis la racine du clone, et toujours en mode éditable : la CLI lit le schéma,
le catalogue et le blueprint à côté de ses sources (`REPO_ROOT` de
`validate.py`). Installée comme un paquet ordinaire, elle les chercherait dans
son environnement et ne les trouverait pas.

Par pipx, dont l'aide dit « --editable, -e  Install a project in editable
mode » (`pipx install --help`, pipx 1.17.11, lue le 2026-12-08) :

```bash
pipx install --editable ./apps/cli
```

Par uv, dont l'aide dit « Install the target package in editable mode »
(`uv tool install --help`, uv 0.12.23, lue le 2026-12-08) :

```bash
uv tool install --editable ./apps/cli
```

uv sait aussi télécharger son propre Python. Pour qu'il utilise celui du poste,
l'option `--no-python-downloads` existe : « Disable automatic downloads of
Python » (<https://docs.astral.sh/uv/reference/cli/>, section
`uv tool install`, lue le 2026-12-02) :

```bash
uv tool install --editable --no-python-downloads ./apps/cli
```

Ces deux voies résolvent les dépendances elles-mêmes, sans le verrou à
empreintes `requirements.lock`. Le lanceur du plugin, lui, l'applique avec
`--require-hashes` ([README du plugin](../plugin/README.md)).

Pour ne pas passer par uv du tout, installer Python 3.12 ou plus depuis
python.org ou depuis la distribution, puis pipx. La CLI n'importe ni n'appelle
uv nulle part (ADR-003, condition 1).

## `celian validate`

```bash
celian validate <spec> [--catalog DIR] [--schema FILE]
```

Lit la spec, la valide contre le schéma, applique les règles, puis la résout
contre le catalogue. Ne crée aucun fichier.

- code 0 : `ok: <spec>: valid, N bricks resolved` ;
- code 1 : une ligne `error: ...` par erreur, sur la sortie d'erreur ;
- code 2 : l'environnement refuse (Python, Copier ou Jinja2 sous le plancher,
  schéma ou catalogue illisible).

Un champ ouvert qui ne bloque pas sort en `warning: <brique> on <cible>:
<champ> open, owner <porteur>`, sans changer le code.

## `celian generate`

```bash
celian generate <spec> <destination> [--blueprint-ref SHA]
```

Fait `validate`, puis rend le blueprint dans `<destination>`, qui n'existe pas
ou est vide. Le rendu se fait dans un dossier voisin, puis prend le nom de la
destination : un échec laisse la destination comme elle était.

Le dépôt rendu contient :

- `celian.spec.yaml`, la spec copiée octet pour octet ;
- `celian.lock.yaml`, le SHA du blueprint, la version du schéma, le catalogue
  lu (`catalog.sha256`, empreinte SHA-256 de ses fichiers, et
  `catalog.verified_on`, sa vérification la plus récente) et l'option résolue
  de chaque brique avec sa date de vérification ;
- un dépôt Git initialisé, sans commit, dont l'index porte tous les fichiers
  du rendu ; l'arbre qu'ils forment est enregistré dans
  `.git/celian/base-tree`, la référence de `celian check`.

Chaque étape affiche sa durée (`step render: 0.482 s`). `--blueprint-ref` est un
SHA de commit complet de 40 caractères, par défaut le `HEAD` du dépôt qui porte
la CLI. Une étiquette, une branche ou un SHA abrégé est refusé.

Les refus de `generate` sont de code 2 et nomment leur condition :

- version de Copier, de Jinja2 ou de Python sous le plancher ;
- source qui n'est pas le blueprint du dépôt de CELIAN ;
- `--blueprint-ref` qui n'est pas un SHA complet ;
- `_tasks`, `_migrations` ou `_jinja_extensions` dans le blueprint, un
  `!include` ou un `_templates_suffix` dans son `copier.yml` ;
- destination qui n'est pas vide.

Copier tourne sans confiance (`unsafe` faux, aucune option `--trust`), avec un
fichier de réglages temporaire sans liste `trust`, quel que soit celui du poste
(ADR-002, conditions 5 et 7).

`.copier-answers.yml` porte l'adresse publique de CELIAN
(`https://github.com/Endikk/CELIAN.git`) en `_src_path`, et le SHA complet du
commit rendu en `_commit`. Aucun chemin du poste n'y figure. Pendant l'appel à
Copier, Git redirige cette adresse vers le clone qui porte la CLI et n'autorise
que le protocole `file` : la génération ne touche pas au réseau.

## `celian update`

```bash
celian update <dossier> [--blueprint-ref SHA] [--schema FILE] [--catalog DIR]
```

Met à jour le projet généré `<dossier>`, racine de son dépôt Git, du commit N
qu'il porte vers le commit N+1 (`--blueprint-ref`, par défaut le `HEAD` du
dépôt qui porte la CLI). Les réponses sont recalculées depuis
`celian.spec.yaml`, sans entretien.

Avant tout appel à Copier, la commande refuse, sans rien écrire : un dépôt sans
commit ou qui n'est pas propre, un `.copier-answers.yml` absent ou illisible,
un `_src_path` autre que l'adresse publique, un `_commit` hors des formes
acceptées, inconnu du clone, différent du `blueprint_sha` de `celian.lock.yaml`
ou qui ne précède pas N+1, un blueprint N ou N+1 qui exécuterait du code.

- code 0 : `ok: <dossier>: <sha N> -> <sha N+1>`, ou `already at <sha>` si N
  égale N+1 ;
- code 1 : `celian.spec.yaml` refusée, rien d'écrit ;
- code 2 : refus avant écriture, ou échec de Copier ou de Git, sur une ligne
  `error: <champ ou étape>: <raison>` ;
- code 3 : mise à jour écrite, une ligne `conflict: <fichier>` par fichier à
  résoudre, sur la sortie d'erreur.

Un fichier que N+1 supprime alors que le projet l'avait modifié est un conflit :
Copier l'efface sans le signaler, la CLI le compare à son rendu en N et donne la
commande `git restore` qui le ramène. `celian.lock.yaml` suit N+1, conflit ou
non. La CLI ne committe rien. Sur le code 0 seulement, elle enregistre de
nouveau l'arbre de référence de `celian check` dans `.git/celian/base-tree`,
par un index à elle, sans toucher à celui de l'équipe, et remet à zéro le
compte des corrections.

## `celian doctor`

```bash
celian doctor [--prerequisites FILE]
```

Cherche sur le `PATH` chaque outil de la liste, par défaut
`apps/plugin/data/prerequisites.yaml` du dépôt, avant l'entretien. La recherche se
fait par `shutil.which` : aucun outil n'est lancé, donc aucune version n'est
lue. Elle ne garde du `PATH` que les dossiers absolus qui existent, comme
`check` : une entrée vide, `.` ou relative ne compte pas (S37-6). Le
[README de CELIAN](../../README.md#prérequis) reprend la liste.

- code 0 : `ok: <liste>: N tools found on the PATH` ;
- code 2 : une ligne `missing: <outil>: <lien officiel>` par outil absent, dans
  l'ordre de la liste, sur la sortie d'erreur. Pour les outils que pose
  `tests/tools/install.sh` (Task, conftest, kubeconform, Kustomize, OpenTofu,
  Trivy, Betterleaks), la ligne ne porte pas de lien, et une dernière ligne
  `install: bash <script> <dossier> <outils>` donne la commande : le script du
  golden repo, qui fige les versions et vérifie les SHA-256. Le dossier est
  `CELIAN_TOOLS_DIR`, que le lanceur du plugin fixe à
  `${CLAUDE_PLUGIN_DATA}/tools` et met en tête du `PATH` de la CLI (E43-1).
  Sans cette variable, ou quand le dossier ou le chemin du script porte un
  caractère d'une catégorie Unicode qui commence par C (Cc, Cf, Cs, Co, Cn),
  U+2028 ou U+2029, il n'y a pas de ligne `install:` et chaque outil garde son
  lien : le skill `start` lance la ligne telle quelle (S43-2, S43-4, E44-4,
  S59-3). Les lettres hors ASCII passent. Le lanceur refuse dans
  `CLAUDE_PLUGIN_DATA` les seuls Cc, U+2028 et U+2029 ; ou une
  ligne `error: ...` quand
  la liste est illisible ou qu'une entrée n'a pas un nom simple, un lien
  `https://` sans espace ni caractère de contrôle, une date de lecture et au
  moins une étape.

## `celian web`

```bash
celian web
```

Sert le parcours du plugin dans une page, sur `127.0.0.1` et un port libre,
pour le dossier courant, jusqu'à `Ctrl+C` (code 0). Chaque appel de l'API
porte le jeton du lancement ; le texte des ADR vient des règles
d'`adr_draft.py`. Détail et limites : [apps/web/README.md](../web/README.md).

## `celian answers`

```bash
celian answers <réponses> [--set ID=CHOICE]... [--set-file ID | --set-stdin ID] [--delimiter D]
               [--pending | --out <spec>] [--github-account <compte>] [--questions FILE]
               [--catalog DIR] [--schema FILE]
```

Écrit les réponses de l'entretien dans le fichier `<réponses>`, puis en tire
la spec. `--set ID=CHOICE` écrit la réponse à une question de type choix,
l'`id` d'une entrée de sa liste, et peut se répéter. Sur un texte ou une
liste, `--set` est refusé, code 2 (S40-6). Une réponse libre, texte ou liste,
s'écrit une fois par appel, après les `--set`, par l'une des deux options
suivantes, jamais dans la ligne de commande, où le shell interpréterait
`$(...)` avant toute vérification (S37-1) :

- `--set-file ID` lit la réponse dans le fichier que le dernier `--pending` a
  nommé, puis le retire (S39-2, S40-1). Le skill `start` du plugin s'en sert
  pour tout texte et toute liste : l'agent écrit la réponse avec l'outil Write
  de Claude Code au chemin `answer_file`, et le texte ne passe jamais par le
  shell. La commande ne porte aucun chemin : la CLI le reconstruit depuis le
  fichier de réponses et le délimiteur. Le fichier vit dans le dossier
  `.celian-answer-files`, à côté du fichier de réponses, hors de `~/.claude/`.
  La CLI ouvre ce dossier sans suivre de lien, puis vérifie par son
  descripteur qu'il appartient à l'utilisateur et reste en 0700. Elle ouvre
  et retire le fichier par ce même descripteur (S40-2), sans suivre de lien et
  sans attendre : il doit être un fichier régulier de l'utilisateur, de 4096
  octets au plus. Un fichier vide est la réponse vide. Un refus qui tombe
  avant la lecture le dit, `left unread`, et laisse le fichier en place
  (S40-4) ;
- `--set-stdin ID` lit la réponse sur l'entrée standard, pour une personne au
  terminal. Une entrée sans aucun octet est refusée ; la réponse vide s'écrit
  par une ligne vide.

`--pending` crée le dossier `.celian-answer-files` en 0700 à côté du fichier
de réponses, ou le referme en 0700 : un dépôt cloné le laisse ouvert, Git ne
garde aucun droit de dossier. Un lien, un objet qui n'est pas un dossier ou un
dossier d'un autre compte est refusé, code 2. Il y écrit un `.gitignore` qui
porte `*` quand il en manque un, y compris dans un dossier créé par le plugin
0.1.x, sans suivre de lien (S41-4, S47-8). Puis il retire du dossier les
fichiers dont le nom a la forme d'un délimiteur, laissés par un refus avant
lecture ou par une session coupée, sans suivre de lien et sans toucher à un
dossier (S40-4).

Les deux exigent `--delimiter D`, égal au dernier que `--pending` a tiré
(`CELIAN_ANSWER_` et 32 chiffres hexadécimaux, par le module `secrets`) ; il
sert une fois, et une réponse qui le contient est refusée (S37-9). Ce refus
retire aussi le délimiteur du fichier de réponses : il est usé, et la réponse
suivante attend un nouveau `--pending` (S39-3). Tout autre refus le laisse
valable.

Une réponse tient sur une ligne : un saut de ligne est refusé, par n'importe
quelle option, comme une réponse de plus de 4096 octets ou qui n'est pas du
texte UTF-8. Chaque réponse, tapée ou trouvée dans le fichier de réponses, doit
tenir la forme du champ de la spec qu'elle remplit (motif, longueur, nombre
d'éléments), et ne porte aucun caractère d'une catégorie Unicode qui commence
par C (Cc, Cf, Cs, Co, Cn), ni U+2028 ou U+2029 (S39-1, S40-3). Un choix hors
de sa liste est refusé avant toute écriture. Un fichier de réponses refusé
l'est sans qu'aucune de ses valeurs ne soit imprimée. Son champ `updated_at`
manque, ou a la seule forme qu'écrit la CLI, `2026-12-01T09:00:00+00:00` entre
guillemets ; sinon le fichier est refusé, puisque la CLI le réécrit tel
qu'elle l'a trouvé (S40-5). `--pending` imprime en JSON un objet :
`delimiter`, `answer_file` (le chemin absolu du fichier de la prochaine
réponse libre), `answered` (les réponses déjà dans le fichier, avec le texte
de leur question) et `questions` (les questions restantes). Sur un fichier
qui porte déjà des réponses, un `--pending` qui n'en écrit aucune imprime
`resumed:` sur la
sortie d'erreur (S37-7). `--out` écrit la spec une fois valide.
`--github-account` n'accepte que la forme d'un identifiant GitHub (S37-10). Le
fichier de réponses et la spec s'écrivent par `mkstemp` puis `os.replace`, et
aucun des deux ne peut être un lien (S37-4). La commande ne lance aucun
processus.

- code 0 : réponse écrite, questions imprimées, ou spec écrite et valide ;
- code 1 : réponses qui donnent une spec refusée, une ligne `missing: <id>` par
  réponse manquante ;
- code 2 : fichier illisible ou hors de sa forme, question inconnue ou non
  affichée, réponse refusée (choix hors liste, hors de la forme de son champ,
  caractère interdit, plusieurs lignes, entrée standard vide, trop longue ou
  hors UTF-8, délimiteur contenu), `--set` sur un texte ou une liste, chemin
  donné à `--set-file`, dossier des réponses libres ou fichier refusé (lien,
  objet qui n'est pas un dossier ou un fichier régulier, autre compte, dossier
  ouvert), deux réponses libres dans un appel ou une réponse libre doublée
  d'un `--set` sur la même question, `--delimiter` absent, faux ou sans
  réponse libre, compte GitHub hors de la règle, `updated_at` hors de sa
  forme, fichier de réponses ou spec qui est un lien.

## `celian adr-write` et `celian adr-check`

```bash
celian adr-write <dossier> [--questions FILE] [--catalog DIR] [--schema FILE]
celian adr-check <dossier> [--questions FILE] [--catalog DIR] [--schema FILE]
```

`adr-write` écrit dans `docs/adr/` du projet généré un ADR par champ de la spec
qui modifie l'architecture : les cibles avec la région, le profil, et un par
brique dotée d'un mode d'hébergement. Soit 2 ADR pour un projet local seul, 5 pour
GCP seul, 6 pour les deux. La CLI rend les faits depuis la spec, les questions
de l'entretien et le catalogue ; le contexte et les conséquences reviennent à
l'agent du plugin, entre les lignes `<!-- celian:agent context -->` (ou
`consequences`) et `<!-- celian:agent end -->`. Relancée, la commande garde ce
texte et réécrit le reste.

`adr-check` n'écrit rien. Il vérifie que chaque champ a son ADR et chaque ADR
son champ, que la raison de l'entretien est reprise mot pour mot, que les faits
sont ceux du catalogue et que l'agent a écrit ses deux sections.

Les deux commandes refusent un catalogue dont l'empreinte diffère de celle que
`celian.lock.yaml` a enregistrée à la génération.

- code 0 : `ok: <dossier>: N ADR written in docs/adr`, ou `N ADR match the spec
  and the catalog` ;
- code 1 : spec refusée, ou une ligne `error: <fichier>: <champ>: [<règle>]
  <raison>` par écart ;
- code 2 : dossier, spec ou verrou absent, verrou sans empreinte du catalogue ou
  avec une autre, catalogue ou questions illisibles.

## `celian check`

```bash
celian check <dossier> [--json]
```

Lance les vérifications du projet généré `<dossier>`, racine de son dépôt Git,
et compte les corrections de l'agent (spec 004, D32, RS-07). `generate` a
enregistré l'arbre du rendu dans `.git/celian/base-tree` : tous les fichiers
sont indexés, rien n'est committé.

Avant de lancer quoi que ce soit, la commande refuse :

- un `.git/config` qui porte une clé hors de la liste blanche, un hook autre
  que les exemples, `pre-commit` et `commit-msg`, un `.git/info/attributes`,
  ou un `.git/commondir`, qui ferait lire à Git les hooks et la configuration
  d'un autre dossier (code 3) ;
- un changement hors de la zone de l'agent : il ajoute ou modifie des fichiers
  Markdown placés directement sous `docs/adr/`, et modifie la spec avec
  l'accord du tech lead. Un fichier ignoré neuf compte aussi, sauf sous
  `.task/` (code 3). `.DS_Store` et `Thumbs.db`, à toute profondeur, ne
  comptent pas et n'entrent jamais dans l'index ;
- un outil absent du `PATH`, ou qui se trouve dans le projet (code 2).

Vient d'abord `celian adr-check`, dans le même processus : un ADR mal relié
sort en quelques secondes, et son échec saute les vérifications du blueprint.
Puis, dans l'ordre, les entrées de la table fermée de `toolrun.py` : les hooks
sur les seuls ADR de l'agent s'il y en a
(`pre-commit run --show-diff-on-failure --files`), les hooks sur tout le dépôt
(`pre-commit run --all-files --show-diff-on-failure`), `task -x check`,
`task -x test` et `task -x up` si le rendu a `local/`. Un échec du blueprint
arrête les suivantes. Chaque outil reçoit un environnement construit depuis
une liste blanche, sans `SKIP` ni variable `GIT_*`, `TASK_*` ou `PROFILE`, et
a un délai : à l'échéance, tout son groupe de processus est arrêté. Le journal
complet va dans `.git/celian/logs/<passage>-<entrée>.log`, lisible par son
seul propriétaire ; le rapport n'en garde que la fin, nettoyée et masquée.

- code 0 : tout passe ;
- code 1 : seul un fichier de l'agent échoue (hooks sur ses ADR, `adr-check`) ;
- code 2 : environnement (outil absent, refus du préalable de `task up`, délai
  dépassé, autre `check` en cours). Une vérification du blueprint qui échoue
  avec une ligne `wrong tool: <outil>: ...` dans son journal (S09, S38, hook de
  Betterleaks : outil absent ou d'une autre version que celle figée) rend 2,
  raison `wrong_tool`, si l'outil est de la liste de `doctor` (E43-2). La
  vérification donne alors ces outils dans `wrong_tools` et, dans `install`,
  la commande de `tests/tools/install.sh` du projet pour ceux qu'il installe,
  construite par la CLI seule ; aucun texte du journal n'y entre, et
  `output_tail` garde la fin de sortie habituelle sans les lignes
  `wrong tool:` (S43-1, S43-3) ;
- code 3 : une personne doit agir, avec la raison `outside_zone`, `blueprint`
  (échec des hooks, du statique, des tests ou du démarrage, ou fichier modifié
  par une vérification) ou `limit` (quatrième correction).

Le passage initial porte le numéro 0, chaque changement de l'arbre en ajoute
un, trois corrections au plus. Un nouveau passage sur le même arbre garde son
numéro : installer un outil après un code 2 ne coûte pas de correction. Une
mise à jour réussie par `celian update` remet le compte à zéro.
`--json` imprime le rapport décrit dans `data-model.md`. Sans `--json`, une
ligne par vérification avec sa durée, puis `result: <statut>, attempt N of 3`.

## `celian commit`

```bash
celian commit <dossier>
```

Fait le premier commit du projet généré `<dossier>`, avec les hooks du projet,
si le dernier `celian check` a rendu `pass` pour l'arbre courant (spec 004,
FR-014, RS-08). Le message est constant,
`chore: generate the project from the CELIAN blueprint`, sans aucune donnée de
l'entretien ; le hook commitlint du projet l'accepte. L'auteur du commit vient
de la configuration Git du poste.

Comme `check`, la commande refuse d'abord un `.git/` modifié (code 3) et un
autre `check` ou `commit` en cours (code 2). Elle refuse ensuite :

- un dépôt qui a déjà un commit (code 3) ;
- un `core.hooksPath` posé dans la configuration Git du poste : les hooks du
  projet ne tourneraient pas (code 2) ;
- l'absence de `pass` pour l'arbre courant : `last-check.json` absent ou
  illisible, dernier `check` qui n'a pas rendu `pass`, ou arbre changé depuis,
  un ADR compris (code 3) ;
- un changement hors de la zone de l'agent depuis le rendu, un fichier ignoré
  neuf compris, un `.env` par exemple (code 3).

Viennent alors deux entrées de la table fermée de `toolrun.py` :
`pre-commit install --overwrite`, qui pose les hooks `pre-commit` et
`commit-msg` à la place de tout hook déjà là, puis, après un nouveau contrôle
de `.git/hooks/`, `git commit -q -m "<message>"`, sans `--no-verify` ni `-n`,
et sans `SKIP` dans l'environnement. Seule cette dernière entrée reçoit
`SSH_AUTH_SOCK` et `GPG_AGENT_INFO` quand ils sont définis, pour un poste qui
signe ses commits. Les hooks du projet que lance le commit, commitlint et ses
paquets npm compris, en héritent : pendant le commit, ils peuvent
s'authentifier par l'agent SSH, comme lors d'un `git commit` lancé à la main
(E34-4). Journaux : `.git/celian/logs/<passage>-hooks-install.log`
et `.git/celian/logs/<passage>-commit.log`, du passage qui a rendu `pass`.

- code 0 : commit fait, une ligne `committed: <sha> <message>` ;
- code 2 : environnement (dossier qui n'est pas un rendu, autre exécution en
  cours, `core.hooksPath` du poste, outil absent, échec ou délai dépassé de
  l'installation des hooks ou du commit : auteur absent, signature impossible,
  hook qui refuse) ;
- code 3 : pas de `pass` pour l'arbre courant, commit déjà fait, `.git/` ou
  zone modifiés ; une ligne `refused: <raison>` par refus.

## Ce que la CLI ne fait pas

- Aucun appel à `tofu`, `gcloud`, `kubectl` ni `docker` par la CLI elle-même,
  aucune connexion réseau de sa part, aucune lecture de secret : la socket d'un
  agent de signature n'est qu'un chemin, passé au seul `git commit`, donc aussi
  aux hooks du projet qu'il lance (E34-4). Elle lance
  `git` et les sept entrées de la table fermée de `toolrun.py`, rien d'autre.
  Les outils que lance `celian check` ouvrent le réseau (environnements des
  hooks, registres d'images, `tofu init`, base de Trivy), et `task up` crée un
  cluster kind et des conteneurs sur le poste.
- Pas d'entretien ni de modèle de langage : la CLI part d'une spec déjà écrite.
- Ni dépôt distant ni push : `celian commit` fait le premier commit en local,
  le skill de livraison crée le dépôt GitHub et pousse après la confirmation du
  tech lead.
