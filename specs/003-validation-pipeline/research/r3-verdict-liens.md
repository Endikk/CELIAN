# R3 : verdict de la matrice, liens morts (D6), scripts qui appellent un absent (E14-11)

[QA] Recherche du 2026-12-03 pour le plan de la spec 003. Base lue : le worktree
`scratchpad/p4/spec` au commit `9ee825e` (origin/main `5c6f9c0` plus le commit de
la spec 003). Lecture seule, avec grep, awk et shellcheck. Aucun rendu réel :
la CLI est en Python, interdit ici. Pour `local-lite`, `local-standard`,
`both-lite` et `gcp-only`, j'ai fait un pseudo-rendu awk des gabarits : les
conditions sur `targets` et `profile` sont évaluées, le reste du Jinja reste
tel quel. Pour `both-standard`, le golden fait foi. Tout résultat tiré du
pseudo-rendu est à confirmer sur un vrai rendu de la CLI. Ce sera le premier
test rouge du plan.

Légende des chemins du blueprint : `<local>` vaut
`{% if 'local' in targets %}local{% endif %}` et `<gcp>` vaut
`{% if 'gcp' in targets %}gcp{% endif %}`, sous `blueprints/saas-b2b/`.

## 1. Verdict regroupé (D22, FR-006, FR-007)

### 1.1 Ce qui existe

[QA] Aujourd'hui, aucun filtre ne fait sauter la matrice. `ci.yml` n'a ni job
`changes` ni filtre `paths` (`.github/workflows/ci.yml:3-8`), et
`blueprint-matrix` n'a ni `needs` ni `if` (`ci.yml:175-206`). Ses cinq parties
tournent sur chaque PR et chaque push sur `main`. Le job `changes` vit dans
l'autre workflow (`.github/workflows/golden-saas-b2b.yml:261-289`). Sa règle est
dans `scripts/ci/changed-code.sh:9-31` : tout ce qui est sous `docs/` ou
`specs/` et tout `*.md` compte comme de la documentation, sauf
`golden/saas-b2b/README.md`. Un diff vide ou illisible donne `code=true`
(`changed-code.sh:29-31`, `golden-saas-b2b.yml:284-289`).

[QA] `scripts/ci/e2e-verdict.sh` prend trois arguments (`:16-19`) : le résultat
de `changes`, sa sortie `code`, et le résultat des parties. Il refuse si
`changes` n'a pas réussi (`:24-27`). Ensuite, `true:success` et
`false:skipped` passent, et tout le reste est refusé (`:29-48`). Ses six
messages disent « e2e-lite » en dur (`:25`, `:31`, `:33`, `:37`, `:41`, `:45`),
alors que `e2e-standard` l'appelle aussi (`golden-saas-b2b.yml:455-460`) : en
cas d'échec, `e2e-standard` affiche le nom d'un autre contrôle.

[QA] `tests/ci/e2e-split-test.sh` vérifie trois choses. D'abord, la
classification des fichiers changés (`:55-70`). Ensuite, dix cas du verdict
(`:74-83`), sur le seul code de sortie : la sortie est jetée (`:45`), donc
rien ne prouve que le message nomme quoi que ce soit. Enfin, la forme du
workflow et du ruleset : nom exact, `if: always()`, `needs`, `fail-fast: false`,
un seul job qui porte le nom requis, la matrice égale aux parties de `run.sh`,
et un ruleset qui exige l'agrégat et jamais une partie (`:96-163`). Le test
tourne dans le job `static` (`golden-saas-b2b.yml:79-82`).

[QA] Quatre contraintes pèsent sur la forme du verdict.

- Un job de matrice ne donne qu'un seul résultat à `needs`. La preuve est dans
  le dépôt : `e2e-lite` reçoit un seul `needs.e2e-lite-part.result` pour quatre
  parties (`golden-saas-b2b.yml:382`). Depuis `needs`, un verdict ne peut donc
  pas nommer la partie d'une matrice qui a échoué, ce que FR-006 exige. La
  règle exacte d'agrégation n'a pas été relue à la source (voir la fin du
  fichier).
- Un job sauté par son `if` rend « Success », d'où `always()` sur un contrôle
  requis (RS-17, `specs/001-golden-repo-saas-b2b/research.md:1309`, page de
  docs.github.com lue le 2026-11-23, `:1316`).
- `ci.yml` se relance aussi sur l'événement `edited` d'une PR (`ci.yml:5-6`),
  pour revérifier le titre. Des démarrages sur kind placés dans `ci.yml`
  repartiraient à chaque retouche du titre.
- Le bout en bout du golden est dans `golden-saas-b2b.yml` (`:311-460`). Un
  verdict de `ci.yml` ne peut pas le prendre dans ses `needs` : à ma
  connaissance, `needs` ne vise que les jobs du même workflow, ce que je n'ai
  pas relu à la source. SC-001 (spec.md:188), qui met « bout en bout complet
  pour le golden » dans le verdict, ne tient pas tel quel.

### 1.2 Proposition

[QA] **Un workflow dédié**, `.github/workflows/blueprint-matrix.yml`, sur
`pull_request` (`opened`, `synchronize`, `reopened`) et `push` sur `main`, sans
filtre `paths` (RS-17) et avec un groupe de concurrence propre. On y déplace la
matrice statique de `ci.yml`. Aucun contexte requis n'est touché, puisque le
ruleset ne nomme aucune partie (`.github/rulesets/main.json:41-75`). Le titre
reste vérifié par `ci.yml`.

[QA] **Les parties deviennent des jobs explicites, sans `strategy.matrix`**,
pour que `needs.<id>.result` nomme chacune. Les étapes communes vont dans des
actions composites locales (`.github/actions/matrix-static/`,
`.github/actions/matrix-boot/`), ce qui évite de copier cinq fois les 45 lignes
de la partie statique. Une action composite ne change pas le nom du job : le
contexte reste le `name:` du job, la convention que suit le ruleset
(research.md:1309). Onze jobs :

| id du job | `name:` (contexte) | Garde |
| --- | --- | --- |
| `changes` | `changes` | aucune, copie de `golden-saas-b2b.yml:267-289` |
| `static-<combo>` (×5) | `matrix-static (<combo>)` | aucune, tourne toujours |
| `boot-local-lite`, `boot-local-standard`, `boot-both-lite` | `matrix-boot (<combo>)` | `if: needs.changes.outputs.code == 'true'` |
| `e16-gcp-only` | `matrix-e16 (gcp-only)` | même garde |
| `upgrade` | `matrix-upgrade` | même garde |
| `blueprint-matrix` | `blueprint-matrix` | `if: always()` |

[QA] **Nom requis : `blueprint-matrix`.** C'est le nom que portent D22
(ROADMAP.md:140-143) et le plan de phase (ROADMAP.md:20-21). Les parties
quittent le préfixe `blueprint-matrix (...)` pour `matrix-...`. GitHub compare
les contextes en entier, donc `blueprint-matrix` ne se confond pas en droit
avec `blueprint-matrix (local-lite)`. Mais le dépôt a une règle : aucune partie
ne porte le nom requis, et aucun ruleset ne nomme une partie
(`e2e-split-test.sh:133-135`, `:159-163`). Avec des préfixes distincts, cette
règle se vérifie par un grep, sans cas particulier. Aucun contexte requis ne
casse au renommage.

[QA] **Forme du verdict.** Les résultats passent par l'environnement, un par
partie. Ce n'est jamais une donnée de l'utilisateur, et on évite `toJSON` plus
`jq`.

```yaml
  # The check that the ruleset of main requires (D22). It stands for every
  # part, runs whatever happens to them (if: always(), research RS-17), and
  # names each part that did not pass.
  blueprint-matrix:
    name: blueprint-matrix
    needs: [changes, static-local-lite, static-local-standard, static-both-lite,
            static-both-standard, static-gcp-only, boot-local-lite,
            boot-local-standard, boot-both-lite, e16-gcp-only, upgrade]
    if: always()
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Check every part of the matrix
        env:
          CHANGES_RESULT: ${{ needs.changes.result }}
          CODE: ${{ needs.changes.outputs.code }}
          STATIC_LOCAL_LITE: ${{ needs.static-local-lite.result }}
          # ... one variable per part, eleven in all
          UPGRADE: ${{ needs.upgrade.result }}
        run: bash scripts/ci/matrix-verdict.sh
```

[QA] **Réutiliser `e2e-verdict.sh`.** On l'étend d'une option `--name <contrôle>`
placée en tête, qui remplace « e2e-lite » dans les six messages. Sans l'option,
le comportement reste celui d'aujourd'hui, et `e2e-lite` ne change pas.
`e2e-standard` passe `--name e2e-standard`, ce qui corrige son message. Le
nouveau `scripts/ci/matrix-verdict.sh` porte la table des onze parties : id,
variable d'environnement, nom affiché, gardée ou non. Pour chaque partie :

- variable vide : la partie manque, refus qui la nomme (« matrix-static (gcp-only) is missing ») ;
- partie statique : seul `success` passe ;
- partie gardée : appel de `bash scripts/ci/e2e-verdict.sh --name "<nom>" "$CHANGES_RESULT" "$CODE" "<résultat>"`,
  qui garde la règle de `false:skipped` en un seul endroit.

Le script liste toutes les parties en échec avant de sortir en 1. Un délai
dépassé ou une annulation donne un résultat différent de `success` : la partie
est refusée avec son nom, comme le veut le cas limite de spec.md:146.

[QA] **Test : `tests/ci/matrix-verdict-test.sh`**, sur le modèle de
`e2e-split-test.sh`, sans réseau ni moteur de conteneurs. Contrairement à
`:45`, il garde la sortie et vérifie que le nom de la partie y figure
(FR-006). Cas du verdict :

1. toutes les parties vertes, `code=true` : vert ;
2. une partie statique en `failure` : rouge, sortie qui contient `matrix-static (gcp-only)` ;
3. un démarrage en `cancelled` : rouge, nommé ;
4. un démarrage `skipped` avec `code=true` : rouge, nommé ;
5. `code=false`, parties gardées `skipped`, statiques `success` : vert ;
6. `code=false` et une partie statique `skipped` : rouge (une partie statique ne saute jamais) ;
7. `code=false` et une partie gardée qui a tourné : rouge, comme `e2e-split-test.sh:79` ;
8. une variable de partie vide : rouge, « missing » et le nom ;
9. `changes` en `failure` ou `cancelled`, ou `code` vide : rouge ;
10. deux parties rouges : les deux nommées ;
11. `e2e-verdict.sh --name x` affiche `x`, et sans l'option affiche toujours `e2e-lite`.

[QA] Cas de forme, lus dans les fichiers :

- le job `blueprint-matrix` porte `name: blueprint-matrix` et `if: always()` ;
- ses `needs` contiennent `changes` et chaque id de la table du script, ni plus ni moins ;
- un seul job, tous workflows confondus, porte ce nom ;
- aucun job de partie ne le porte ;
- les parties statiques couvrent exactement les cinq combinaisons de
  `tests/matrix/test_matrix_combinations.py:70-76` ;
- les démarrages couvrent exactement `local-lite`, `local-standard` et
  `both-lite` (FR-002) ;
- chaque partie gardée porte la garde, et aucune partie statique n'en porte ;
- `changes` a `fetch-depth: 2` et appelle `changed-code.sh` ;
- le workflow n'a ni `edited` ni `paths` ;
- `main.json` exige `"context": "blueprint-matrix"` et ne nomme aucun contexte `matrix-`.

[QA] Le test tourne comme étape du job `pre-commit` de `ci.yml`, qui est requis,
sur le précédent de `check-renovate.sh` (`ci.yml:54-61`). Le rouge se prouve en
local, avant le script.

[QA] **Ruleset.** On ajoute `{"context": "blueprint-matrix"}` à
`required_status_checks` (`.github/rulesets/main.json:41-75`). Le reste ne
bouge pas, `strict_required_status_checks_policy` compris. L'ordre compte. Le
fichier change dans la PR qui crée le job. Lucas lance
`scripts/github/apply-settings.sh` après la fusion, jamais avant : un contexte
exigé qu'aucun job ne rapporte resterait en attente et bloquerait toutes les
PR (research.md:1309). Un agent compare ensuite le ruleset en ligne au fichier
(US2, scénario 4). Question au passage : le ruleset de CELIAN ne porte aucun
`integration_id`, alors que celui des projets générés fixe 15368
(`golden/saas-b2b/docs/blueprint.md:366`). L'aligner est un choix du DSI.

### 1.3 Risques

[QA] La partie E16 sur `gcp-only` ne se construit pas telle quelle. Le script
n'est rendu qu'avec les deux cibles
(`<gcp>/tests/{% if 'local' in targets and 'gcp' in targets %}e16-configsync-kind.sh{% endif %}.jinja`).
Il lit des fichiers de `local/` (`golden/saas-b2b/gcp/tests/e16-configsync-kind.sh:143-145`
et `:163-165`). Et Config Sync lit la couche à une URL Git publique, sur un
commit poussé (`:120-135`, `golden-saas-b2b.yml:486-489`). Le rendu `gcp-only`
n'est poussé nulle part. C'est à trancher par [OPS] avant de figer la table.

[QA] SC-001 est à reformuler. Le verdict couvre les parties de son workflow ; le
bout en bout du golden reste porté par `e2e-lite` et `e2e-standard`, déjà
exigés. `gcp-on-kind`, le contrôle E16 du golden, n'est pas exigé
(`golden-saas-b2b.yml:467-468`, `main.json:41-75`). L'exiger, ou non, revient
au DSI pour la GATE 4.

## 2. D6, liens morts (FR-013)

### 2.1 Liens Markdown relatifs du golden (`both-standard`)

[QA] Six fichiers Markdown. Aucun lien de style référence ni `href`.
`.github/pull_request_template.md` et `docs/architecture.md` n'ont aucun lien.
GitHub résout un lien relatif depuis le dossier du fichier qui le porte.

| Fichier:ligne | Cible écrite | Résolue | État |
| --- | --- | --- | --- |
| `README.md:5` | `docs/blueprint.md` | `docs/blueprint.md` | présent |
| `README.md:17` | `gcp/README.md` | `gcp/README.md` | présent |
| `README.md:71` | `docs/blueprint.md` | `docs/blueprint.md` | présent |
| `docs/blueprint.md:291` | `gcp/README.md` | `docs/gcp/README.md` | **absent** |
| `docs/blueprint.md:291` | `gcp/budget/README.md` | `docs/gcp/budget/README.md` | **absent** |
| `docs/blueprint.md:293` | `gcp/README.md` | `docs/gcp/README.md` | **absent** |
| `docs/blueprint.md:311` | `gcp/README.md` | `docs/gcp/README.md` | **absent** |
| `docs/blueprint.md:356` | `gcp/README.md` | `docs/gcp/README.md` | **absent** |
| `gcp/README.md:5` | `budget/README.md` | `gcp/budget/README.md` | présent |
| `gcp/README.md:115` | `budget/README.md` | `gcp/budget/README.md` | présent |
| `gcp/README.md:130` | `../README.md#démontage-en-deux-temps` | `README.md` | **ancre absente** : `README.md` n'a que les titres des lignes 1, 7, 19, 55 et 69 ; le titre est à `docs/blueprint.md:305` |

[QA] Le golden a donc 11 liens relatifs, dont 6 morts : 5 vers un fichier
absent, 1 vers une ancre absente. Il y a aussi un lien absolu
(`docs/blueprint.md:303`). La cause des cinq premiers vient de D5 :
`docs/blueprint.md` était le README à la racine, et ses liens partent encore de
la racine. S18 ne le voit pas, parce qu'il résout depuis la racine
(`golden/saas-b2b/tests/static/s18-readme.sh:361`) et saute tout lien en `../`
(`:359`). Il ne lit d'ailleurs que `docs/blueprint.md` (`:54`).

[QA] Par rendu, d'après les conditions des gabarits :

- `local-lite` et `local-standard` : 2 liens relatifs (`README.md.jinja:5` et
  `:42`), 0 mort. Le lien vers `gcp/README.md` (`README.md.jinja:16-18`) et la
  section GCP de `docs/blueprint.md.jinja` (`:260-286`, ligne `:327`) n'y sont
  pas rendus.
- `both-lite`, `both-standard` et `gcp-only` : 11 liens relatifs, 6 morts. Les
  cinq de `docs/blueprint.md.jinja:262` (deux liens), `:264`, `:282` et `:327`
  sont sous `'gcp' in targets`, et `gcp/README.md` est rendu dès que `gcp` est
  visée.

### 2.2 Renvois en clair vers CELIAN

[QA] Comptés sur le golden, hors fichiers vendorés (`local/vendor/`,
`gcp/vendor/`, `tests/schemas/`), soit 748 fichiers. Les 16 `specs/` de
`local/vendor/envoy-gateway/gateway-crds-helm.yaml` sont des adresses d'OpenID,
écartées.

| Motif | Occurrences | Fichiers |
| --- | --- | --- |
| `ADR-NNN` | 1 129 | 301 |
| `RS-NN` | 431 | 205 |
| écart `Exx-yy` | 61 | 29 |
| `BENCH-NNN` | 45 | 35 |
| « écart NNN » ou « gap NNN » | 141 | 76 |
| `tasks.md` | 158 | 85 |
| chemin `specs/NNN-` | 3 | 2 |
| `docs/adr` | 1 | 1 |

[QA] 377 des 748 fichiers portent au moins un de ces renvois, presque tous dans
des commentaires de code. Dans le Markdown, en comptant aussi « spécification
00N de CELIAN » : `README.md` 5, `docs/blueprint.md` 62, `gcp/README.md` 3,
`gcp/budget/README.md` 2, les deux autres 0. Les 5 du `README.md` viennent du
catalogue, par `blocking_reason` (par exemple `catalog/cache.yaml:59`, rendu par
`README.md.jinja:23`). Le catalogue est hors de la spec 003 (spec.md:204).

[QA] Les renvois en forme de chemin, ceux qu'un lecteur voudrait suivre, sont
dans `docs/blueprint.md` aux lignes 47, 125, 204, 243 et 411 (« spécification
001 de CELIAN », 10 fois, et `docs/adr/` à la ligne 411), et aux lignes 268,
269, 297 et 407 (« écart NNN » de `tasks.md`). Dans les scripts, `specs/` n'est
lu que par `tests/static/s20-api-routes.sh:45`, sous la garde « le golden est
dans CELIAN » (`:46`). `celian.spec.yaml:1` est un commentaire repris de
l'exemple de spec.

[QA] Pour recompter :
`grep -r -o -E '\bADR-[0-9]{3}\b' golden/saas-b2b | grep -v -E '^golden/saas-b2b/(local/vendor|gcp/vendor|tests/schemas)/' | wc -l`,
puis le même grep avec chaque motif du tableau.

### 2.3 Ce qui existe déjà

[QA] La ligne de D6 est `golden/saas-b2b/docs/blueprint.md:5`, venue de
`docs/blueprint.md.jinja:5`. Elle renvoie à `https://github.com/Endikk/CELIAN`
sans commit, et `tests/blueprint/test_layer_common.py:94` vérifie seulement que
l'adresse y figure. D6 lui-même : ROADMAP.md:163-165 et
`specs/002-blueprint-spec-cli/golden-inventory.md:147`. E8-38 notait déjà les
liens faux (`specs/002-blueprint-spec-cli/tasks.md:615`), et E11-13 a gardé les
renvois (`:565`).

[QA] Aucun test de liens Markdown dans `tests/blueprint/` ni dans
`tests/matrix/`. Les seuls « liens » testés sont les liens symboliques
(`tests/blueprint/hygiene_support.py:16`, `:106`, et
`test_template_hygiene.py:174-196`, ADR-002, condition 6).
`tests/matrix/test_rendered_markdown.py` lit trois fichiers seulement
(`:39`), pour le format et les adresses nues, pas pour les liens. Le seul
contrôle de liens est S18, limité et faux comme on l'a vu.

### 2.4 Règle proposée

[QA] Cette règle est à valider par le DSI. Elle a quatre volets.

- **R1, lien relatif.** Résolu depuis le dossier du fichier qui le porte, il
  désigne un fichier du rendu. Son ancre, s'il en a une, désigne un titre de ce
  fichier. Aucun lien relatif ne sort de la racine du rendu. Aucune exception.
- **R2, renvoi à suivre vers CELIAN.** Les renvois en chemin du Markdown (les
  neuf lignes de 2.2) deviennent des liens absolus de la forme
  `https://github.com/Endikk/CELIAN/blob/<SHA>/<chemin>`. Un seul SHA pour tout
  le blueprint, posé une fois, par exemple par un `{% set %}` en tête de
  `docs/blueprint.md.jinja`, seul fichier concerné aujourd'hui. Le chemin doit
  exister à ce commit. La ligne 5 prend le même SHA.
- **R3, identifiant en clair.** `ADR-NNN`, `RS-NN`, `Exx-yy`, `BENCH-NNN` et
  « écart NNN » restent tels quels dans les commentaires et la prose, sans
  lien. La ligne 5 les rattache au dépôt public ; elle cite aussi `BENCH` et
  `tasks.md`. Les réécrire toucherait 377 fichiers sur 748, et les renvois du
  `README.md` viennent du catalogue, hors périmètre.
- **R4, chemin lu par un script.** Il n'est permis que sous la garde « le
  golden est dans CELIAN », comme dans `s20-api-routes.sh:45-46`.

[QA] Pourquoi un SHA constant et pas `_commit` : `scripts/golden/compare.sh`
compare `docs/blueprint.md` octet à octet. Il n'exclut que
`.copier-answers.yml` et `celian.lock.yaml` (`compare.sh:7-8`, `:38-39`). Un
fichier ne peut pas contenir le SHA du commit qui le porte : avec `_commit`, le
golden ne serait jamais égal au rendu de HEAD. Et `copier update` réécrirait
chaque lien à chaque mise à jour.

[QA] L'autre voie est la suppression : retirer les neuf renvois en chemin et
garder la seule ligne 5. FR-013 l'accepte aussi. Elle coûte moins cher, mais le
lecteur perd l'accès direct au document.

### 2.5 Test sur les cinq rendus

[QA] Nouveau fichier `tests/matrix/test_render_links.py`, dans le job `cli`
(requis, `ci.yml:96-98`), qui reprend `rendered()` de
`tests/blueprint/render.py:100-104` et la table `COMBINATIONS`. Le test est
paramétré par combinaison et par fichier : chaque `*.md` du rendu, pas trois
fichiers.
Les liens sont lus hors des blocs et des extraits de code, comme dans
`_prose_lines` (`test_rendered_markdown.py:45-55`). Contrôles :

- R1 : `(dossier du fichier / cible)` normalisé reste sous la racine et existe ;
  l'ancre est égale à l'identifiant d'un titre de la cible ;
- R2 : tout lien vers `github.com/Endikk/CELIAN` a la forme `/blob/<40 hex>/`,
  le même SHA partout, et le chemin existe dans l'arbre de CELIAN. Dans un job
  qui a l'historique (`golden-render` a `fetch-depth: 0`, `ci.yml:148`),
  `git cat-file -e <sha>:<chemin>` le vérifie au commit ;
- R2 bis : aucun chemin de CELIAN (`specs/NNN-`, `docs/adr/`,
  `docs/benchmarks/`) dans la prose du Markdown hors d'un lien absolu.

[QA] Le rouge attendu aujourd'hui : 6 échecs sur `both-lite`, `both-standard` et
`gcp-only`, 0 sur `local-*`. Dans le blueprint, S18 doit aussi résoudre depuis
le dossier du fichier et cesser de sauter `../` (`s18-readme.sh:354-362` du
golden). C'est le contrôle que le projet garde pour lui. `test_rendered_markdown.py:39`
peut passer à tous les `*.md` du rendu. La règle d'identifiant des titres de
GitHub (minuscules, ponctuation retirée, espaces en tirets, accents gardés)
n'est pas relue à la source : voir la fin du fichier.

## 3. E14-11, scripts qui appellent un absent (FR-012)

### 3.1 Ce que disent les écarts

[QA] E14-11 (`specs/002-blueprint-spec-cli/tasks.md:705`) :
`tests/scan/scan-images.sh` et `tests/scan/e27-pulled-images.sh` sont rendus
en `gcp-only` alors que `local/scripts/image-inventory.sh` ne l'est pas. Les
rendre conditionnels touche S26, S32, `Taskfile.yml.jinja` et l'inventaire.
E13-24 (`:691`) a laissé S26 en `gcp-only` avec ses seules sections 1 à 4, et
S32 avec `check` et `unit`.

### 3.2 Fichiers rendus en `gcp-only`

| Fichier | Constat en `gcp-only` | Correction proposée |
| --- | --- | --- |
| `tests/scan/scan-images.sh.jinja` | `app_script` et `exception_files` ne sont affectées que sous `local` (`:72-73`), `refs` aussi (`:154`). Sous `set -euo pipefail` (`:66`), le script s'arrête à `:146` sur une variable non définie. Shellcheck 0.11.0 sur le pseudo-rendu : `SC2154` trois fois (`app_script`, `exception_files`, `refs`) ; zéro sur le golden. | Nom conditionnel `tests/scan/{% if 'local' in targets %}scan-images.sh{% endif %}.jinja`, puis retrait des conditions `local` internes, devenues toujours vraies. |
| `tests/scan/e27-pulled-images.sh.jinja` | Appelle `scan-images.sh` (`:38`, `:50`, `:63`). Aucun appelant en `gcp-only` : `e2e.yml` n'est rendu qu'avec `local` (job `scan-images`, `:129-151`), `test:images` aussi (`Taskfile.yml.jinja:91-105`), et la ligne E27 de S32 est sous `local` (`:186-233`). | Nom conditionnel `local`. |
| `tests/scan/image-classes.sh` | Utilisé seulement par la section 7 de S26 (dans le bloc `local`, `:180-884`) et par S25 (couche `local`). En `gcp-only`, seule sa présence est vérifiée (`s26-scan-policy.sh.jinja:74`). | Nom conditionnel `local`. |
| `tests/static/fakes/docker` et `trivy` | Lus seulement par la section 5 de S26 (`:184-185`, bloc `local`). | Dossier conditionnel `local`. Le `find` de `:161` tolère son absence. |
| `tests/static/s26-scan-policy.sh.jinja` | La boucle de `:74` exige `$scan`, `$e27` et `$classes`. Une fois les fichiers conditionnels, S26 échouerait en `gcp-only`. | Passer ces trois chemins de `:74` sous `local`. Garder les affectations de `:55-56` : la section 4 les lit sous `set -u` (`:48`, `:171`). |
| `tests/static/s32-generated-ci.sh.jinja` | N'appelle rien d'absent : jobs `check unit` (`:176`), E27 sous `local` (`:186-233`), cas sous `local` (`:357-358`). | Rien d'obligatoire. Au choix, `cases_dir` (`:47`) sous `local`. |
| `Taskfile.yml.jinja` | Le commentaire `:23-26` nomme le job `scan-images` et `scan-images.sh` hors condition. Aucune tâche ne les appelle en `gcp-only`. | Passer `:23-26` sous `local`. |
| `blueprints/saas-b2b-inventory.yaml` | `e27-pulled-images.sh` (`:861-865`) et `scan-images.sh` (`:868-872`) n'ont pas de `when_targets` ; `image-classes.sh` et `fakes/` tombent dans les motifs larges. | `when_targets: [local]` sur les deux entrées, comme à `:124-128`, plus des entrées explicites pour `image-classes.sh` et `tests/static/fakes/`. `golden-inventory.md` suit. |
| `tests/tools/install.sh.jinja` (trouvé en plus) | L'option `kind`, annoncée par l'usage (`:95`), lit `local/scripts/lib/preflight-checks.sh` (`:88`, `:207-210`). En `gcp-only`, `install.sh <dir> kind` s'arrête. Aucun appelant en `gcp-only`. | Branche `kind` et mention dans l'usage sous `local`. |
| `tests/static/s18-readme.sh.jinja` (trouvé en plus) | `checks` est affectée (`:55`) mais lue seulement sous `local` (`:63`, `:340`). | Facultatif. |

[QA] `.betterleaks.toml` ne cite aucun de ces chemins (grep vide), donc les
renommages ne recréent pas le piège de E14-14. Il faut quand même le revérifier
sur le diff squashé avant la fusion (spec.md:152).

[QA] Une conséquence pour le projet lui-même. Son `ci.yml` lance tous les hooks
sur tous les fichiers (`blueprints/saas-b2b/.github/workflows/ci.yml:45`), dont
shellcheck (`.pre-commit-config.yaml.jinja:63-66`, sans option ni
`.shellcheckrc`). Un projet `gcp-only` aurait donc une CI rouge dès le premier
push, sur `tests/scan/scan-images.sh`. C'est à confirmer sur un vrai rendu.

[QA] Point pour [SECU] : un projet `gcp-only` ne scanne aucune image. Son ruleset
n'exige `scan-images` qu'avec `local` (`.github/rulesets/main.json.jinja:57-69`),
et le seul job de scan est dans `e2e.yml`, rendu avec `local` seulement. Les
images de l'API et du front poussées vers Artifact Registry ne passent donc par
aucun scan. Rendre les fichiers conditionnels ne crée pas ce manque, mais le
rend définitif. Il faut l'écrire dans `docs/blueprint.md`, ou prévoir un scan
pour `gcp`, hors de E14-11.

### 3.3 Trouvé en plus : les rendus `lite` appellent des scripts `standard`

[QA] `local/tasks/local.yml` n'est pas un gabarit : il est copié tel quel dans
tous les rendus qui ont `local`. Il appelle `flux.sh` (`:72`, `:81`, `:136`),
`identity.sh` (`:75`, `:86`, `:89`) et `access.sh` (`:114`). Ces trois scripts
ne sont rendus qu'avec `'local' in targets and profile == 'standard'`. Dans
`local-lite` et `both-lite`, cela donne trois problèmes.

- `:136`, tâche `app-down` (publique : `task app:down`, `Taskfile.yml.jinja:60-63`) :
  aucune garde. L'appel échoue dans tout rendu `lite`, avant de retirer le
  miroir et l'application.
- `:114`, tâche `access` (publique : `task access`, `Taskfile.yml.jinja:49-53`) :
  aucune garde, même échec.
- `:72-90` : la garde est `if: [ "$(preflight.sh profile)" = standard ]`.
  `choose_profile` (`<local>/scripts/lib/preflight-checks.sh:398-425`, pas un
  gabarit) retient `standard` dès que le moteur déclare 3 584 Mio ou plus
  (`:67`, `:402-404`). Dans un rendu `lite`, sur une machine qui a cette
  mémoire, `task up` appelle donc `flux.sh`, absent.

[QA] Le démarrage court de `local-lite` et de `both-lite` (FR-002) risque
d'échouer pour cette raison, sauf à forcer `PROFILE=lite`, ce qui cacherait le
défaut à l'utilisateur. C'est le même fond que E13-20 (`tasks.md:689`), resté
ouvert côté exécution. La question « le blueprint retire, ou `task up` choisit »
de `golden-inventory.md:74` n'a pas été tranchée. Corrections proposées, à
trancher par [DEV] et [ARCHI] :

- `local.yml` devient un gabarit ; les commandes propres à `standard` et la
  tâche `access` n'y sont rendues qu'en `standard` ;
- le preflight ne retient que le profil rendu, et refuse `PROFILE=standard`
  dans un rendu `lite` avec un message clair.

### 3.4 FR-012, tel qu'il est écrit, ne voit pas E14-11

[QA] Sur le pseudo-rendu `gcp-only`, je trouve 19 appels littéraux
(`bash`, `source` ou `.` suivi d'un chemin), et aucun vers un fichier absent.
Le défaut de E14-11 a une autre forme : des variables jamais affectées, et des
scripts que plus rien n'appelle. Le même balayage trouve, lui, les 7 appels
morts de 3.3 dans `local-lite` comme dans `both-lite`. Il donne aussi 3 faux
positifs, dans tous les rendus `local` :

- `local/tests/offline/run.sh:34` : `$here/../e2e/lib/guard.sh`, qui existe ;
  le `..` est à normaliser ;
- `p08-pull-wait.sh:358` et `s41-access.sh:265` : le mot `source` est dans le
  texte d'un message.

Le test doit donc lire les appels en position de commande, et normaliser `..`.

### 3.5 Test générique proposé

[QA] Nouveau fichier `tests/matrix/test_render_calls.py`, sur les cinq rendus,
dans le job `cli`. Il porte trois contrôles.

- **(a) Appels.** Sources lues : chaque `*.sh`, `Taskfile.yml`,
  `local/tasks/*.yml`, `gcp/tasks/*.yml`, et les `run:` de
  `.github/workflows/*.yml`. On retire les commentaires. Un appel en position
  de commande (début de ligne, après `;`, `&&`, `||`, `|`, `(`, `$(`, le tiret suivi d'une espace,
  `cmd:` ou `run:`) avec `bash`, `sh`, `source` ou `.`, suivi d'un chemin
  littéral, de `$root/...`, de `$here/...` (résolu depuis le dossier du
  script) ou d'une variable affectée d'un chemin littéral dans le même fichier
  (`scan="tests/scan/scan-images.sh"` puis `bash "$scan"`). Le chemin
  normalisé doit exister dans le rendu. Une commande Task avec `if:` compte
  comme un appel (voir 3.3). Message attendu :
  `<combinaison>: <fichier>:<ligne> calls <chemin>, absent from the render`
  (FR-015). Rouge attendu aujourd'hui : 7 appels sur `local-lite` comme sur
  `both-lite`.
- **(b) Variables jamais affectées.** Shellcheck avec `-i SC2154`, que j'ai
  essayé en local et qui ne sort que ce code. Shellcheck n'est pas dans le
  verrou du job `cli`, et le test existant saute sans lui
  (`tests/blueprint/test_generated_workflows.py:208-211`, E13-9,
  `tasks.md:678`). Ce contrôle va donc dans la partie statique de la matrice :
  on y lance le hook du rendu lui-même, `pre-commit run shellcheck --all-files`,
  ce que fait le `ci.yml` du projet. On prouve ainsi la CI du projet. Rouge
  attendu : `gcp-only`, trois `SC2154`.
- **(c) Scripts orphelins.** Chaque fichier sous `tests/scan/` a au moins un
  appelant parmi les points d'entrée du rendu (Taskfile, tâches, workflows,
  scripts déjà atteints). Rouge attendu : `gcp-only`, pour `e27`,
  `scan-images.sh` et `image-classes.sh`. Je limite ce contrôle à
  `tests/scan/` pour éviter le bruit.

[QA] Pour le plan, je propose de reformuler FR-012 et US4, scénario 1 :
« aucun appel vers un absent, aucune variable lue sans être affectée, aucun
script de scan sans appelant ».

## Faits non relus à la source aujourd'hui

[QA] Ces faits sont à vérifier sur la source officielle avant d'entrer dans le
plan :

- sur docs.github.com, page des contextes, section `needs` : la valeur de
  `needs.<id>.result` pour un job de matrice, et la valeur d'un job qui dépasse
  `timeout-minutes`. Le verdict proposé n'en dépend pas : tout ce qui n'est pas
  `success` est refusé ;
- sur docs.github.com, syntaxe des workflows, `jobs.<id>.needs` : un job ne
  vise que les jobs de son propre workflow. Ce point fonde la reformulation de
  SC-001 ;
- le nom de contexte d'un job qui utilise une action composite locale, qui
  doit rester le `name:` du job ;
- la règle d'identifiant des titres Markdown sur GitHub, pour les ancres
  (documentation de GitHub, ou règle MD051 de markdownlint) ;
- shellcheck : vérifié en local seulement, `/opt/homebrew/bin/shellcheck`
  0.11.0, version du hook figé `v0.11.0.1` (`.pre-commit-config.yaml:84`).
  `SC2154` sort sur le pseudo-rendu `gcp-only`, rien sur le golden.
