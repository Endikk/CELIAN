# R2. Mise à jour de N à N+1 : `celian update`, `_src_path`, `_commit`

Recherche [DEV] pour le plan de la spec 003 (US3, FR-008 à FR-011, H2, cas
limites). Lecture seule, 2026-12-03. Aucun fichier du dépôt modifié.

## Sources

- Dépôt : worktree `scratchpad/p4/spec`, commit
  `9ee825e4cca73a6e49a469e68ac6623bf05cc10d` (origin/main plus la spec 003).
- Copier 9.19.1, version du verrou (`cli/requirements.lock:19`). Code lu dans
  la copie installée par pre-commit :
  `~/.cache/pre-commit/repoz1yduap_/py_env-python3/lib/python3.13/site-packages/copier/`.
  Version lue dans `copier-9.19.1.dist-info/METADATA`. Empreintes SHA-256 de
  `_main.py`, `_template.py`, `_vcs.py`, `_cli.py`, `_subproject.py` et
  `errors.py` recalculées : égales au `RECORD` du paquet. `_subproject.py`
  recoupé au tag sur
  <https://raw.githubusercontent.com/copier-org/copier/v9.19.1/copier/_subproject.py>,
  lu le 2026-12-03. Les renvois `copier/<fichier>:<ligne>` visent cette copie.
- dunamai 1.26.5 et plumbum 2.0.2, même copie, versions égales au verrou
  (`cli/requirements.lock:23` et `:226`).
- Git, lus le 2026-12-03 : <https://git-scm.com/docs/git-config>
  (`url.<base>.insteadOf`, `protocol.allow`, `core.abbrev`,
  `GIT_CONFIG_COUNT`), <https://git-scm.com/docs/gitrevisions>,
  <https://git-scm.com/docs/git-describe>.
- actions/checkout v7.0.1, la version figée dans `.github/workflows/ci.yml:30`
  et suivantes :
  <https://github.com/actions/checkout/blob/v7.0.1/README.md>, lu le 2026-12-03.
- release-please :
  <https://github.com/googleapis/release-please/blob/main/docs/manifest-releaser.md>,
  lu le 2026-12-03.
- Mesure sur le poste, 2026-12-03 : git 2.54.0 (Apple Git-157).

## Q1. Ce que fait `celian generate` aujourd'hui

- `source` et `celian_root` valent tous deux `REPO_ROOT`, le clone qui porte la
  CLI (`cli/src/celian/cli.py:84-97`).
- La ref est `--blueprint-ref` ou `git rev-parse HEAD` du clone. Trois gardes :
  SHA complet de 40 hex (`guards.py:42-48`), source égale au clone
  (`guards.py:51-57`), aucun code exécuté dans le commit rendu
  (`guards.py:60-105`). Voir `generate.py:98-110`.
- Appel : `run_copy(str(source), destination, data=..., vcs_ref=sha,
  defaults=True, overwrite=False, quiet=True, unsafe=False)`
  (`copier_run.py:57-73`), dans `isolated_settings()` qui pointe
  `COPIER_SETTINGS_PATH` vers un fichier `defaults: {}` sans `trust`
  (`copier_run.py:40-54`).
- Rendu dans un dossier voisin, puis `git init -b main` sans commit, puis
  renommage (`generate.py:120-150`).
- Le fichier de réponses vient de
  `blueprints/saas-b2b/{{_copier_conf.answers_file}}.jinja:1`
  (`{{ _copier_answers|to_nice_yaml -}}`). Copier y écrit `_commit` =
  `Template.commit` et `_src_path` = `Template.url` (`copier/_main.py:381-385`),
  et `url` est le `src_path` donné à `run_copy`, tel quel
  (`copier/_main.py:1247-1255`).
  - `_src_path` est donc le chemin absolu du clone, celui du poste (ici sous
    `/Users/<compte>/Documents/`). Deux tests le lisent comme un chemin :
    `tests/blueprint/test_golden_equals_render.py:60-74`.
  - `_commit` est la sortie de `git describe --tags --always` dans le clone
    temporaire (`copier/_template.py:296-301`). Aucune étiquette n'existe au
    2026-12-03 (`git tag -l` vide, `git ls-remote --tags origin` vide,
    `.release-please-manifest.json` à `0.0.0`) : c'est un SHA abrégé, mesuré
    `9ee825e` au commit courant. Le SHA complet n'est que dans
    `celian.lock.yaml`, clé `blueprint_sha` (`generate.py:153-172`).
- Écart. L'ADR-020 (`docs/adr/ADR-020-disposition-blueprint.md:61`) écrit que
  la CLI retire `GIT_DIR`, `GIT_WORK_TREE` et `GIT_INDEX_FILE` avant Copier. Le
  code de la CLI ne le fait pas : `git grep GIT_ cli/src` ne trouve que
  `gitrun.py`, qui ne sert pas à Copier. Seuls `scripts/golden/render.sh:43-44`
  et `tests/blueprint/conftest.py:42-54` le font. plumbum copie `os.environ` une
  fois, à son import (`plumbum/machines/local.py:115` et `:206`) : un
  changement de `os.environ` après coup n'atteint pas les Git de Copier. Il faut
  le gestionnaire `local.env(...)` (`plumbum/machines/env.py:86-101`). Cela
  confirme l'explication que l'ADR-020 laissait « probable ».

## Q2. `run_update` dans Copier 9.19.1

### Source et version

- La fonction publique `run_update` n'a pas de paramètre `src_path`
  (`copier/_main.py:1854-1906`). `Worker.src_path` vaut alors `None` et la
  source vient de `_src_path` du fichier de réponses (`:1247-1255`, docstring
  `:150-158`).
- `vcs_ref` s'impose à l'appel (`:1859`) et fixe N+1 (`resolved_vcs_ref`,
  `:1225-1235`). Sans lui, Copier prend la dernière étiquette PEP 440 de la
  source, ou `HEAD` s'il n'y en a pas (`copier/_template.py:587`,
  `copier/_vcs.py:161-199`). La CLI doit toujours passer le SHA complet de N+1
  (condition 3).
- N vient toujours du fichier : `Subproject.template` vaut
  `Template(url=_src_path, ref=_commit)` (`copier/_subproject.py:73-82`).
- Imposer la source ne dispense pas de `_src_path`. L'ancien rendu et le rendu
  de comparaison prennent `src_path=self.subproject.template.url`
  (`copier/_main.py:1423` et `:1500`), même avec un `Worker` construit sur une
  autre source. Le rendu viendrait d'une source et la différence d'une autre.
  Conclusion : `_src_path` se vérifie, il ne se remplace pas.
- `_src_path` est cloné avant tout contrôle de Copier. `run_update` commence par
  `_check_unsafe("update")` (`:1353`), qui lit `self.subproject.template`
  (`:317-325`), donc clone la source. Le refus d'un dépôt sale vient après.
  C'est le vecteur de GHSA-g3fv-fhjg-54xh que cite l'ADR-002, condition 4
  (`docs/adr/ADR-002-moteur-templates.md:47`) : le contrôle de la CLI passe
  avant le premier appel à Copier.
- Adresse distante ou chemin local. `get_repo` reconnaît `https://github.com/`
  et tout ce qui finit par `.git` (`copier/_vcs.py:125-158`). Une adresse
  distante passe par un miroir `git clone --mirror`, rafraîchi par
  `git remote update --prune` à chaque usage (`:279-319`), rangé dans
  `COPIER_CACHE_DIR` ou le cache de l'utilisateur (`:202-211`), puis
  `git worktree add --detach --force -- <dossier> <ref>` (`:322-345`). Un chemin
  local est cloné par `git clone --no-checkout`, puis `checkout -f` sur la ref
  résolue par `_resolve_ref` (`:347-374`, `:376-458`).

### `_commit` en forme `git describe`

- Il sert de ref (`copier/_subproject.py:76-81`). En local, `_resolve_ref`
  l'envoie à `git cat-file --batch-check` par l'entrée standard et n'accepte
  qu'un SHA de 40 à 64 hex en retour (`copier/_vcs.py:356-374`). En distant, il
  part en argument de `worktree add` sans passer par `_resolve_ref`
  (`:332-334`) : seul le contrôle de la CLI le borne.
- Git accepte `<étiquette>-<n>-g<sha abrégé>` comme révision
  (`<describeOutput>`) et un SHA abrégé « unique within the repository »
  (`<sha1>`), d'après gitrevisions.
- L'ancien rendu reprend `vcs_ref=self.subproject.template.commit`, un
  `describe` recalculé dans le clone (`copier/_main.py:1424`).
- La version sert au refus de rétrogradation (`:1379-1383`). dunamai la lit
  avec `Pattern.DefaultUnprefixed`, `v` facultatif (`dunamai/__init__.py:132`).
  Sans étiquette, dunamai retombe sur `0.0.0` avec une distance égale à
  `git rev-list --count HEAD` (`dunamai/__init__.py:1246-1262`, `:1050`). Sinon,
  Copier lit `<base>-<n>-g<hash>` comme `<base>.post<n>+<hash>`
  (`copier/_template.py:647-673`). Les étiquettes de release-please seront
  `v<version>`, puisque `include-component-in-tag` vaut `false`
  (`release-please-config.json:5`, page manifest-releaser).

### Conflits et code de sortie

- Deux modes : `inline`, le défaut, et `rej` (`copier/_main.py:220-221`, `:266`,
  `copier/_cli.py:398-405`).
- Le patch de l'équipe passe par `git apply --reject` avec `retcode=None` : un
  rejet ne lève rien (`copier/_main.py:1577-1599`). En `inline`, chaque `.rej`
  devient un `git merge-file` à trois voies, étiquettes `before updating` et
  `after updating`, le `.rej` est supprimé, et un fichier qui garde des
  marqueurs reçoit trois étages dans l'index (`:1600-1706`). En `rej`, ce bloc
  ne tourne pas : les `.rej` restent et l'index ne marque rien.
- Étages écrits par le code : 2 pour la version de l'équipe (`:1683`), 1 pour
  l'ancien rendu (`:1693`), 3 pour le rendu N+1 (`:1703`). Le commentaire du
  code dit autre chose ; le code fait foi. `git checkout --theirs` donne donc le
  rendu N+1.
- Un conflit ne lève aucune exception. L'API revient normalement, et la
  commande `copier update` rend 0 : `_handle_exceptions` rend 1 pour
  `UserMessageError`, 4 pour `UnsafeTemplateError`, 0 sinon
  (`copier/_cli.py:76-93`). La condition 9 tient toujours.

### Dépôt propre

- Exigé. Projet hors Git refusé (`copier/_main.py:1355-1358`). Projet sale
  refusé, `git status --porcelain -- <projet>` non vide, fichiers non suivis
  compris (`:1359-1363`, `copier/_subproject.py:38-49`). `overwrite=True`
  exigé (`:1384-1388`). Rétrogradation refusée (`:1379-1383`).
- Ce refus tombe après le clonage de `_src_path` (voir plus haut).

### Deux comportements qui touchent la spec

- Fichier supprimé par N+1 et modifié par l'équipe. `_remove_old_files`
  supprime tout fichier de l'ancien rendu absent du nouveau, sans regarder s'il
  a changé (`copier/_main.py:1709`, `:1957-1996`). Le `git merge-file` qui
  précède échoue sans bruit faute de fichier N+1 (`retcode=None`). Lecture du
  code : suppression silencieuse, contraire au cas limite de la spec. La CLI
  doit la détecter (Q5). Le test rouge U22 la prouvera.
- `_skip_if_exists` : voir Q6.

## Q3. Forme de `_src_path`

Contraintes : condition 4 (la source est un blueprint de CELIAN), FR-011 (aucun
chemin du poste), CI sans réseau vers GitHub pendant l'épreuve, et une valeur
que Copier sait cloner, puisqu'il la lit toujours (Q2).

### Option A, retenue : l'adresse publique

`https://github.com/Endikk/CELIAN.git`, le remote `origin` du dépôt
(`README.md:74`). Le dépôt est public depuis le 15/11/2026 (`CLAUDE.md`).

- `generate` passe cette adresse à `run_copy`. Copier l'écrit telle quelle
  (`copier/_main.py:383`).
- Pendant chaque appel à Copier, la CLI ouvre `plumbum.local.env(...)` avec des
  paires `GIT_CONFIG_COUNT` :
  `url.<celian_root>.insteadOf=https://github.com/Endikk/CELIAN.git`,
  `protocol.allow=never`, `protocol.file.allow=always`, `core.abbrev=no` (Q4),
  `gc.auto=0` et `maintenance.auto=false` (`ADR-020:62`).
- git-config : insteadOf réécrit « Any URL that starts with this value », et
  « the longest match is used » ; « any protocol restrictions will be applied
  to the rewritten URL ». Le protocole `file` couvre « any local file-based
  path (including file:// URLs, or local paths) ». Les paires
  `GIT_CONFIG_COUNT` « override values in configuration files », et `git -c`
  passe devant elles.
- Effet : Copier croit cloner GitHub, Git lit le clone de la CLI. Aucun réseau,
  et une tentative https échoue au lieu de partir. La source est celle de la
  CLI par construction (condition 3).
- Le contrôle de la condition 4 devient une égalité stricte : `_src_path` est
  un scalaire chaîne égal à la constante. Tout le reste est refusé : un chemin
  local qui existe (cas limite de la spec), `gh:Endikk/CELIAN`, une barre
  finale, une adresse `git@`.
- Isolement pendant l'appel : `GIT_CONFIG_GLOBAL=/dev/null` et
  `GIT_CONFIG_NOSYSTEM=1`, comme `render.sh:43-44`, pour qu'aucune règle
  insteadOf du poste ne détourne l'adresse ; `GIT_DIR`, `GIT_WORK_TREE`,
  `GIT_INDEX_FILE` et les `GIT_CONFIG_*` hérités retirés (la fixture de test en
  pose deux, `tests/blueprint/conftest.py:35-39`, que la CLI ne doit pas
  écraser à moitié) ; `COPIER_CACHE_DIR` vers un dossier temporaire supprimé
  après, sans miroir partagé avec un `copier` lancé à la main.
- `copier update` lancé à la main lira GitHub, ce que l'ADR-002 admet hors des
  garanties de CELIAN (`ADR-002:93`).
- Coûts : un `git clone --mirror` local à chaque appel, à mesurer (les étapes
  affichent déjà leur durée, FR-019) ; une constante à changer si le dépôt est
  renommé, transféré ou forké. La même constante sert à D6 (FR-013).
- À prouver par test : la base insteadOf en chemin brut, sans `file://`, sous
  un dossier qui contient une espace et un `é` (le clone de Lucas est sous
  `Développement`).

### Options écartées

- B, le chemin du clone (état actuel). Fuite du chemin du poste, contraire à
  FR-011. Casse chez un coéquipier dont le clone est ailleurs. Un chemin qui
  existe sans être le clone ne se distingue que par `resolve()`.
- C, un miroir pré-rempli dans `COPIER_CACHE_DIR` sous le nom
  `sha256(adresse).git`. Évite insteadOf, mais repose sur la disposition
  interne du cache (`copier/_vcs.py:228-231`, fonctions privées), libre de
  changer à une version mineure.
- D, un jeton propre à CELIAN ou un chemin relatif. Copier ne sait pas le
  cloner : `get_repo` rend `None`, puis `Local template must be a directory`
  (`copier/_template.py:575-594`). Le réécrire avant l'appel salit le dépôt,
  que Copier refuse.

## Q4. Forme de `_commit` et contrôle

- Pendant les appels à Copier, `core.abbrev=no`. Mesure du 2026-12-03, git
  2.54.0 : `git -c core.abbrev=no describe --tags --always` rend
  `9ee825e4cca73a6e49a469e68ac6623bf05cc10d` au lieu de `9ee825e`, et le même
  réglage passé par `GIT_CONFIG_COUNT` aussi. La page de `git describe` ne cite
  pas `core.abbrev`. Celle de `git config` dit « Set the length object names
  are abbreviated to ... If set to "no", no abbreviation is made ».
  Comportement mesuré, non documenté pour describe : un test rouge le fixe sur
  le git des runners.
- Grammaire acceptée, correspondance totale, ASCII :
  1. `[0-9a-f]{40}` : commit sans étiquette atteignable ;
  2. `v<maj>.<min>.<patch>` : commit étiqueté par release-please ;
  3. `v<maj>.<min>.<patch>-<n>-g[0-9a-f]{40}` : commit après une étiquette.

  Si `core.abbrev` ne tient pas sur Linux, repli sur `[0-9a-f]{7,40}` avec les
  mêmes contrôles (E2-6). Refusé avant Copier : `HEAD`, une branche, une valeur
  qui commence par `-`, un saut de ligne, une valeur qui n'est pas une chaîne.
- Contrôle, dans le clone de la CLI, par `run_git` (environnement réduit) :
  1. résoudre l'objet, le hex (formes 1 et 3) ou `refs/tags/<étiquette>`
     (forme 2), par `git rev-parse --verify --quiet <objet>^{commit}` ; inconnu
     ou ambigu : refus ;
  2. forme 3 : l'étiquette existe et précède le commit ;
  3. le SHA complet obtenu égale `blueprint_sha` de `celian.lock.yaml` (RS-04) ;
     sinon refus qui nomme les deux fichiers ;
  4. ce commit précède N+1 ou l'égale (`git merge-base --is-ancestor`) : un
     commit d'une autre branche, ou d'un fork récupéré dans le clone, est
     refusé ;
  5. les gardes de la condition 6 (`execution_refusals`) tournent sur N comme
     sur N+1, puisque Copier rend aussi N (`copier/_main.py:1416-1430`).
- Ce qui prouve l'appartenance : un commit du clone de la CLI, ancêtre du
  commit rendu, égal au verrou, sans code exécuté. C'est la lecture de la
  condition 4 qu'annonçait l'ADR-020 (`:59`), avec le SHA complet en plus.

## Q5. Contrat de `celian update`

```text
celian update <dossier> [--blueprint-ref <sha>] [--schema <fichier>] [--catalog <dossier>]
```

- `<dossier>` : racine Git du projet.
- `--blueprint-ref` : SHA complet de N+1, `HEAD` du clone par défaut, comme
  `generate`.
- Données : celles de `generate`, recalculées depuis
  `<dossier>/celian.spec.yaml` contre le schéma et le catalogue de la CLI, sans
  entretien (US-011). Un changement du catalogue entre N et N+1 arrive avec la
  mise à jour.
- Appel : `run_update(<dossier>, data=..., vcs_ref=<sha N+1>, defaults=True,
  overwrite=True, quiet=True, conflict="inline", unsafe=False)`, dans
  `isolated_settings()` et le contexte Git de Q3 et Q4.

Contrôles avant, dans cet ordre, tous avant le premier appel à Copier, rien
d'écrit en cas de refus :

1. planchers de Python, Copier et Jinja2 (existant) ;
2. `<dossier>` est la racine d'un dépôt Git et porte au moins un commit (un
   projet tout juste généré n'en a pas, `generate.py:141`) ;
3. dépôt propre : `git status --porcelain -z --untracked-files=all` vide ;
4. `.copier-answers.yml` présent, lu par le chargeur strict
   (`cli/src/celian/strict_yaml.py`), puisqu'il vient du projet, donc de
   n'importe quel contributeur (R-23) ;
5. `_src_path` (Q3), `_commit` et `celian.lock.yaml` (Q4) ;
6. N+1 : `ref_refusals`, `source_refusals`, `execution_refusals` ;
7. `celian.spec.yaml` valide à N+1 ;
8. N égal à N+1 : `ok: <dossier>: already at <sha>`, code 0, Copier non
   appelé (cas limite de la spec).

Contrôles après :

1. `git diff --name-only --diff-filter=U -z` : l'index à étages que Copier
   écrit en `inline` ;
2. marqueurs, dans les seuls fichiers que la mise à jour a changés (liste de
   `git status --porcelain -z --untracked-files=all --ignored`) : lignes qui
   commencent par `<<<<<<<` suivi d'une espace ou `>>>>>>>` suivi d'une espace. Pas `=======`, qui est un titre
   Markdown valide. La restriction aux fichiers changés évite le faux positif
   d'un fichier déjà commité qui contient ces lignes ;
3. tout `*.rej`, fichiers ignorés compris ;
4. fichier supprimé par la mise à jour alors que l'équipe l'avait modifié : la
   CLI rend N dans un dossier temporaire avec les réponses de N, comme l'ancien
   rendu de Copier, et compare au contenu de `HEAD`. S'il diffère : conflit
   `removed by the blueprint, changed by the project`, avec la commande qui le
   ramène (`git restore --source=HEAD -- <fichier>`) ;
5. réécrire `blueprint_sha` de `celian.lock.yaml`, conflit ou non : Copier a
   déjà réécrit `_commit`, et les deux doivent rester d'accord.

Codes de sortie :

| Code | Sens |
| --- | --- |
| 0 | mise à jour faite sans conflit, ou rien à faire |
| 1 | `celian.spec.yaml` refusée à N+1, rien d'écrit (même sens que D9) |
| 2 | tout refus avant écriture (environnement, garde, dépôt sale, `_src_path`, `_commit`, verrou) et tout échec de Copier ou de Git (même sens que D9) |
| 3 | nouveau : mise à jour écrite, conflits à résoudre, une ligne `conflict: <fichier>` par fichier sur la sortie d'erreur |

Après un échec en cours de route (code 2), le message rappelle que l'arbre
était propre et que `git status` liste ce qui a été écrit. La CLI ne nettoie
rien elle-même.

Pourquoi un code 3 : la CI et la boucle d'agent de la phase 5 doivent séparer
« rien d'écrit » de « écrit, à résoudre » sans lire la sortie. D9 ne fixe que
`generate`, et 3 l'étend sans le contredire. Si le DSI préfère s'en tenir à 0,
1 et 2, un conflit rend 2 et cette distinction se perd. À trancher au plan, puis
à écrire dans `contracts/cli.md`.

## Q6. Épreuve de N à N+1 dans la CI

### Choix de N et N+1

- Base de la PR et tête : réaliste. Mais la mise à jour est vide quand la PR ne
  touche pas le blueprint, et le conflit n'arrive que si la PR change la ligne
  que l'épreuve modifie. La condition 9 ne serait prouvée que par hasard.
- Étiquette de release-please et tête : la forme réelle du jour 2. Aucune
  étiquette au 2026-12-03 : possible après la première release.
- N+1 synthétique : un commit que l'épreuve pose, dans un clone jetable du
  checkout, au-dessus de N = `HEAD`, et qui change une ligne connue du
  blueprint. Conflit garanti à chaque run, quel que soit le contenu de la PR.
  C'est un commit d'un clone de CELIAN, pas un commit publié : écart avec
  l'exemple de H2, à signaler.

Proposition, deux volets dans un même job :

1. Volet déterministe, à chaque PR. N = commit testé. N+1 = commit synthétique
   qui réécrit la ligne 1 de `blueprints/saas-b2b/Taskfile.yml.jinja`,
   commentaire sans condition (`Taskfile.yml.jinja:1`). Le projet de l'épreuve
   réécrit autrement la même ligne de `Taskfile.yml` : même ligne changée des
   deux côtés, conflit sûr. Il ajoute aussi une règle à `renovate.json`, fichier
   resté au blueprint (D3) que N+1 ne touche pas : elle doit être conservée. Il
   modifie `README.md`, de la liste `_skip_if_exists` : conservé. On laisse
   `.betterleaks.toml` de côté, c'est la configuration du scan de secrets
   (E14-14). La CLI lancée depuis le clone jetable a ce clone pour
   `celian_root`, donc N+1 est bien un commit de son dépôt (condition 3).
2. Volet réel. N = `HEAD^1`, N+1 = `HEAD`. Sur `push` de `main`, `HEAD^1` est
   le commit d'avant la fusion en squash. Sur `pull_request`, c'est le premier
   parent du commit de fusion, à confirmer par un contrôle du job
   (`git merge-base --is-ancestor HEAD^1 origin/main`). Le projet est généré
   par la CLI N+1 avec `--blueprint-ref <N>` : cela marche dès la première PR,
   alors que la CLI de N écrit encore un chemin local. Après la première
   release, passer N à la dernière étiquette.

Après chaque volet : comparer conflits et fichiers conservés à l'attendu,
résoudre en prenant l'étage 3 (rendu N+1, `git checkout --theirs`), puis
`bash tests/run-static.sh`, comme `blueprint-matrix` (`ci.yml:249`).

### `fetch-depth`

`0`, pour trois raisons :

- N doit être dans le clone que Copier reproduit. Le défaut 1 ne l'a pas :
  « Only a single commit is fetched by default » (README de checkout v7.0.1).
- Sur un clone superficiel, Copier avertit (`ShallowCloneWarning`,
  `copier/_vcs.py:412-418`) et dunamai compte les commits dans la limite du
  clone, ce qui fausse la version qui sert au refus de rétrogradation.
- `0` ramène « all history for all branches and tags » (même README), ce que le
  volet sur étiquette demandera. `golden-render` le fait déjà (`ci.yml:148`).

### Effet de `_skip_if_exists`

Il change le résultat :

- un fichier de la liste qui existe n'est jamais réécrit par N+1 :
  `_solve_render_conflict` rend `False` quand `match_skip` répond oui
  (`copier/_main.py:505-513`) ;
- les changements de l'équipe dans ces fichiers sont retirés du patch par
  `git apply --exclude` (`:1552-1566`, `:1585-1586`) ;
- donc ni conflit, ni correctif : un changement de N+1 dans `src/**`,
  `README.md`, `celian.spec.yaml`, `security/scan-exceptions.yaml`,
  `.github/CODEOWNERS` ou `gcp/k8s/values/` (`copier.yml:12-32`) n'arrive
  jamais dans le projet ;
- un fichier de la liste que l'équipe a supprimé revient (`:1446-1449`).

Pour l'épreuve : le fichier de la liste prouve la conservation, pas la fusion.
La fusion se prouve sur `renovate.json` et le conflit sur `Taskfile.yml`, tous
deux hors liste.

## Q7. Tests à écrire en rouge d'abord

Fichiers visés : `tests/cli/test_update.py` (blueprint d'essai de
`tests/cli/generate_testing.py:make_blueprint`, plus un second commit pour
N+1), `tests/cli/test_generate.py`,
`tests/blueprint/test_golden_equals_render.py`, `tests/cli/test_packaging.py`,
`tests/ci/`.

Génération (FR-011) :

- G1 `_src_path` égale la constante ; aucun chemin du poste (`tmp_path`,
  `HOME`, `celian_root`) dans `.copier-answers.yml`.
- G2 `_commit` fait 40 hex et égale `blueprint_sha` du verrou.
- G3 pendant `run_copy`, `local.env` porte insteadOf vers `celian_root`,
  `protocol.allow=never`, `protocol.file.allow=always`,
  `GIT_CONFIG_GLOBAL=/dev/null`, aucun `GIT_DIR`, et un `COPIER_CACHE_DIR`
  temporaire supprimé ensuite.
- G4 rendu réussi avec `celian_root` sous un dossier qui contient une espace et
  un `é`.
- G5 sous ces paires, un clone https quelconque échoue : pas de réseau.
- G6 réécrire `test_the_answers_file_points_to_a_blueprint_of_celian` et
  `test_the_lock_carries_the_sha_that_was_asked`
  (`test_golden_equals_render.py:60-74`), qui lisent `_src_path` comme un
  chemin.

Refus avant écriture, code 2, Copier jamais appelé (le test remplace
`run_update` par une fonction qui échoue), message qui nomme le champ (SC-005) :

- U1 fichier suivi modifié ; U2 fichier non suivi ; U3 projet sans commit ;
  U4 dossier qui n'est pas la racine du dépôt ;
- U5 `.copier-answers.yml` absent ; U6 fichier avec un tag YAML ou une ancre ;
- U7 `_src_path` égal au chemin du clone ; U8 chemin local existant hors du
  clone ; U9 autre adresse, `gh:`, barre finale, valeur qui commence par `-`,
  valeur qui n'est pas une chaîne ;
- U10 `_commit` hors grammaire (`HEAD`, `main`, `--upload-pack=x`, saut de
  ligne) ; U11 bien formé mais inconnu ; U12 différent du verrou ; U13 pas
  ancêtre de N+1 ; U14 N dont le `copier.yml` porte `_tasks` ;
- U15 `--blueprint-ref` abrégé.

Spec et cas vide :

- U16 `celian.spec.yaml` refusée à N+1 : code 1, rien d'écrit.
- U17 N égal à N+1 : code 0, `already at`, arbre inchangé.

Mise à jour :

- U18 changement de N+1 dans un fichier intact du projet : appliqué, code 0,
  `_commit` et verrou à N+1, `_src_path` inchangé.
- U19 modification du projet dans un fichier hors liste que N+1 ne touche pas :
  conservée.
- U20 modification du projet dans un fichier de `_skip_if_exists` que N+1
  change : conservée, changement de N+1 absent, aucun conflit.
- U21 même ligne changée des deux côtés : code 3, fichier listé une fois, dans
  `git diff --diff-filter=U`, marqueurs présents, alors que `run_update` est
  revenu sans exception (condition 9).
- U22 N+1 supprime un fichier que le projet a modifié : code 3,
  `removed by the blueprint, changed by the project`.
- U23 N+1 supprime un fichier intact : supprimé, code 0.
- U24 fichier déjà commité qui contient `<<<<<<<` suivi d'une espace, que la mise à jour ne
  touche pas : aucun conflit signalé.
- U25 un `*.rej` laissé (simulé) : signalé.
- U26 arguments de l'appel : `unsafe=False`, `overwrite=True`,
  `defaults=True`, `conflict="inline"`, `vcs_ref` de 40 hex, réglages isolés.
- U27 exception de Copier en cours de route : code 2, une ligne, sans trace de
  pile.
- U28 parseur : `update <dossier>`, `--blueprint-ref`, `--schema`,
  `--catalog` ; `COMMANDS == ("validate", "generate", "update")`
  (`test_packaging.py:101`, à modifier).

CI :

- C1 la ligne d'ancrage du N+1 synthétique existe
  (`Taskfile.yml.jinja:1`) : sans elle, l'épreuve deviendrait vide sans
  échouer.
- C2 le job de l'épreuve existe, a `fetch-depth: 0`, et entre dans le verdict
  regroupé de la matrice (FR-006), sur le modèle de `tests/ci/e2e-split-test.sh`.

## Décision proposée pour le plan

1. `_src_path` = `https://github.com/Endikk/CELIAN.git`, une seule constante
   dans la CLI, reprise par D6. `generate` et `update` appellent Copier dans un
   contexte `plumbum.local.env` qui réécrit cette adresse vers le clone de la
   CLI, n'autorise que le protocole `file`, isole la configuration Git du
   poste, retire `GIT_DIR` et ses voisins, et donne un `COPIER_CACHE_DIR`
   jetable. Ce contexte ferme aussi l'écart avec `ADR-020:61`.
2. `_commit` en SHA complet par `core.abbrev=no`, grammaire à trois formes,
   résolution dans le clone, égalité avec `celian.lock.yaml`, ascendance de
   N+1, gardes de la condition 6 sur N et sur N+1.
3. `celian update <dossier>` avec les contrôles avant et après de Q5. Codes 0,
   1 et 2 au sens de D9, plus 3 pour « conflits à résoudre », à valider par le
   DSI.
4. Un job CI `update` avec `fetch-depth: 0` : volet synthétique à chaque PR
   (conflit sur `Taskfile.yml`, conservation sur `renovate.json` et
   `README.md`), volet réel de `HEAD^1` à `HEAD`, puis `tests/run-static.sh`.
   Le job entre dans le verdict de la matrice.
5. Tests rouges G1 à G6, U1 à U28, C1 et C2, dans un commit séparé du code.

## Questions ouvertes et risques

- Code 3 : extension de D9, décision du DSI.
- `core.abbrev=no` sur le git des runners Linux : mesuré sur macOS seulement.
  Repli prévu en Q4.
- Suppression silencieuse d'un fichier modifié : établie par lecture du code,
  pas encore par un essai (U22).
- `src/front/package.json` et `package-lock.json` sont dans
  `_skip_if_exists` (`copier.yml:26-27`) : un correctif de dépendance du
  blueprint n'atteint pas les projets par la mise à jour. Leur propre Renovate
  doit le porter. Touche R-11.
- La constante d'adresse casse si le dépôt est renommé, transféré ou forké.
- Coût du miroir local à chaque appel : à mesurer dans la matrice (SC-007).
- `HEAD^1` sur `pull_request` : à confirmer par le contrôle du job, sinon
  prendre la base de l'évènement.
- Projets générés avant ce changement : leur `_src_path` est un chemin local,
  refusé par `update`. Aucun n'est livré à un utilisateur ; le golden ne garde
  pas `.copier-answers.yml` (`scripts/golden/render.sh:32`).
