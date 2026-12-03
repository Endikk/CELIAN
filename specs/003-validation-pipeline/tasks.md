---
description: "Tâches de la fonctionnalité 003 : pipeline de validation blueprint et cible"
---

# Tasks: pipeline de validation blueprint et cible

**Input** : documents de conception de `specs/003-validation-pipeline/` : [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md) et ses annexes, [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md). Écrit par le DSI le 2026-12-03.

**Prerequisites** : plan validé par Lucas le 2026-12-03 ; constitution 2.0.0 ; GATE 3 passée.

**Tests** : demandés (principe I). Dans chaque étape, la tâche de test précède le code qu'elle vérifie, dans un commit séparé. Le rouge se prouve en local avec le seul test visé, jamais avec toute la suite `blueprint-tests`. Un test vert d'emblée prouve qu'il sait échouer, sur un défaut injecté, avant d'être gardé.

**Organisation** : les tâches suivent les étapes 15 à 24 du plan, rangées dans la phase du récit qu'elles rendent testable. Les agents codent en local en parallèle, dans leur worktree, et ne poussent pas. Le DSI fusionne le lot, régénère le golden une seule fois, pousse et ouvre la PR.

## Format: `[ID] [P?] [Story] Description`

- **[P]** : peut avancer en même temps que les autres tâches [P] ; fichiers distincts.
- **[Story]** : US1 à US5, les récits de la spec. Setup, Foundational et Polish n'en portent pas.
- `Étape :` l'étape du plan. `Porteur :` le rôle qui mène la tâche. `Dépend de :` les tâches à finir avant.
- `Trace :` les exigences (FR, SC), puis la décision (D23 à D28, RS-xx) que la tâche tient.
- `Bloquée jusqu'à :` en tête d'une tâche qui attend un fait ou une décision.

## Path Conventions

- Chemins depuis la racine de CELIAN.
- CLI : `cli/src/celian/` ; tests : `tests/cli/`.
- Blueprint : `copier.yml`, `blueprints/saas-b2b/`, inventaire `blueprints/saas-b2b-inventory.yaml` ; tests : `tests/blueprint/`, génération croisée : `tests/matrix/`. La couche locale vit sous `blueprints/saas-b2b/{% if 'local' in targets %}local{% endif %}/`, notée `<local>/` ci-dessous.
- CI : `.github/workflows/`, `.github/actions/`, `scripts/ci/`, `tests/ci/`, `.github/rulesets/main.json`.
- Golden repo : `golden/saas-b2b/`, régénéré par `pre-commit run golden-render --hook-stage manual`, jamais édité à la main.

## Règles qui valent pour toutes les tâches

- Aucune commande cloud, aucun identifiant GCP, aucune machine payante (FR-016, principe X).
- Aucun interpréteur lancé à la main (`python`, `node`, `perl`), ni `curl` ni `wget` : les tests passent par `pre-commit` et par la CI. Aucun `docker run` ni `docker exec` hors du code que la CI lance déjà ; aucun kind en local sauf pour diagnostiquer.
- Aucune version ni syntaxe d'outil tiers sans source lue et datée (principe VIII).
- `--no-verify` interdit ; seul `SKIP=<hook>` est permis, et `SKIP=blueprint-tests` au commit quand le rouge est déjà prouvé avec le test visé.
- Aucun nom de rôle de CELIAN ni « Lucas » dans un fichier rendu (D20, `test_neutral_text`).
- Un fichier renommé qu'une exception de `.betterleaks.toml` couvre se vérifie contre le diff squashé (E14-14).
- Chaque étape note ses écarts dans sa section de « Écarts relevés », sous `E<étape>-<n>`.

---

## Phase 1 : Setup

- [ ] T001 Créer un worktree par étape depuis `origin/main`, après la fusion de la PR #132 : `fix/p4-s15-lite-profile`, `fix/p4-s16-links-calls`, `feat/p4-s17-update`, `feat/p4-s18-gcp-identity`, `feat/p4-s19-matrix-verdict`, `docs/p4-s20-cache-token`, `docs/p4-s21-catalog-identity`, et les consigner dans `CELIAN-a-nettoyer.md` à la fin du lot. Porteur : DSI.

---

## Phase 2 : Foundational (prérequis de US1, US2 et US3)

### Étape 15 : profil d'un rendu `lite` (D23)

- PR : `fix(blueprint): keep a lite render on the lite profile`
- Contrôles mis au vert : `test_lite_profile`, puis `matrix-boot` des rendus `lite`

- [ ] T002 Écrire en rouge `tests/blueprint/test_lite_profile.py`, sur les rendus `local-lite` et `both-lite` produits par l'outillage de rendu de `tests/matrix/` : (a) `bash local/scripts/preflight.sh profile`, avec le faux moteur des tests statiques déclarant 15983 Mio, rend `lite` ; (b) `PROFILE=standard` est refusé, code 1, avec un message qui dit que le rendu ne contient pas le profil `standard` ; (c) chaque commande de `local/tasks/local.yml` du rendu n'appelle que des scripts présents (`flux.sh`, `identity.sh`, `access.sh` aujourd'hui absents en `lite`) ; (d) les workflows et le ruleset rendus d'un projet `lite` n'exigent ni `e2e-standard` ni `offline-standard`. Sur le rendu `local-standard` et sur le golden, le choix selon la mémoire reste celui d'aujourd'hui. Rouge prouvé avec `PYTEST_ADDOPTS="-k test_lite_profile"`. Étape : 15. Porteur : [DEV]. Trace : FR-017, FR-002 ; D23, RS-02.
- [ ] T003 Corriger le blueprint jusqu'au vert de T002 : `<local>/scripts/lib/preflight-checks.sh` (`choose_profile`, ligne 398 au 2026-12-03) ne retient que les profils que le rendu contient ; les tâches de `<local>/tasks/local.yml` qui appellent un script `standard` deviennent conditionnelles ; les workflows et le ruleset du projet rendu suivent le profil. Mettre à jour `blueprints/saas-b2b-inventory.yaml` si un fichier devient un gabarit (RS-02 : aucun digest d'image dans un `.jinja`). Ne pas régénérer le golden (étape 23). Dépend de : T002. Étape : 15. Porteur : [DEV]. Trace : FR-017 ; D23.

### Étape 19, partie A : workflow dédié et parties statiques (D24)

- PR : `ci: run the blueprint matrix in its own workflow with explicit parts`
- Contrôles mis au vert : `tests/ci/matrix-workflow-test.sh`

- [x] T004 [P] (faite le 2026-12-03 : rouge `224ac19`, `bash tests/ci/matrix-workflow-test.sh` sorti en 1 ; vert `a6300b2` ; échoue sur dix défauts injectés dans une copie ; lancé par le job `static` de `golden-saas-b2b.yml`, là où tourne `e2e-split-test.sh`, qui n'a pas de hook pre-commit) Écrire en rouge `tests/ci/matrix-workflow-test.sh`, sans réseau, sur le modèle de `tests/ci/e2e-split-test.sh` : `.github/workflows/blueprint-matrix.yml` existe, tourne sur `pull_request` et `push` de `main` sans `paths:` ; il a un job `changes` et cinq jobs explicites nommés `matrix-static (local-lite)`, `matrix-static (local-standard)`, `matrix-static (both-lite)`, `matrix-static (both-standard)`, `matrix-static (gcp-only)`, sans `strategy.matrix` ; chaque partie appelle l'action composite `.github/actions/render-combination` ; chaque action tierce est figée par SHA ; `ci.yml` n'a plus de job `blueprint-matrix`. Brancher le script dans le hook ou le job qui lance déjà `e2e-split-test.sh`. Étape : 19. Porteur : [OPS]. Trace : FR-001, FR-006 ; D24, RS-04.
- [x] T005 (faite le 2026-12-03 : `a6300b2` ; actionlint, shellcheck et `scripts/renovate/check-renovate.sh` verts en local ; premier run au push du DSI, E19-11) Créer `.github/actions/render-combination/action.yml` (installation du verrou par uv, outils de `golden/saas-b2b/tests/tools/install.sh`, kind et kubectl de `scripts/ci/install-kind-kubectl.sh`, `celian generate` de l'exemple donné) en reprenant les étapes du job `blueprint-matrix` de `.github/workflows/ci.yml:175-206` ; créer `.github/workflows/blueprint-matrix.yml` avec `changes` (même règle que `scripts/ci/changed-code.sh` : seule une PR de documentation saute les parties) et les cinq parties statiques, `permissions: contents: read`, `persist-credentials: false` ; retirer la matrice de `ci.yml`. T004 au vert. Dépend de : T004. Étape : 19. Porteur : [OPS]. Trace : FR-001 ; D24.

**Checkpoint** : un rendu `lite` reste en `lite`, et les cinq parties statiques tournent dans leur workflow.

---

## Phase 3 : User Story 1, prouver que chaque combinaison démarre (P1)

**Goal** : `local-lite`, `local-standard` et `both-lite` démarrent sur kind ; les couches `gcp` de `both-lite` et `gcp-only` sont prouvées identiques à celle du golden.

**Independent Test** : casser un fichier que seul `local-lite` contient ; seule la partie `local-lite` échoue (SC-003, T033).

### Étape 18 : identité des couches `gcp` (D25)

- PR : `test(blueprint): prove the gcp layer of both-lite and gcp-only equals the golden one`

- [ ] T006 [P] [US1] Lire sur docs.github.com le statut que rend un job sauté par `if:` pour un contrôle exigé par un ruleset, et l'écrire avec l'URL et la date dans RS-03 de `specs/003-validation-pipeline/research.md`, avec la conclusion : `gcp-on-kind` peut-il entrer au ruleset sans bloquer une PR de documentation ? Étape : 18. Porteur : [QA]. Trace : FR-003 ; RS-03.
  Non cochée le 2026-12-03 : la page n'a pas été lue ce jour, faute d'outil de lecture web pour l'agent [QA] (E18-4). RS-03 garde un relevé incomplet : la lecture du 2026-11-23, et le fait que `gcp-on-kind` n'a ni `needs` ni `if:` (`golden-saas-b2b.yml:471-496`), donc n'est jamais sauté (E18-5).
- [x] T007 [P] [US1] Ajouter `both-lite` et `gcp-only` aux `CASES` de `tests/blueprint/test_layer_gcp.py` (lignes 52-55 au 2026-12-03) et étendre `tests/blueprint/test_layer_common.py` à `k8s/`. Si le test passe d'emblée, prouver qu'il échoue sur une différence injectée dans un fichier de la couche `gcp` d'un seul rendu, et le noter en E18. Étape : 18. Porteur : [QA]. Trace : FR-003, FR-004 ; D25, H3.
  Preuve : commit `41bfc1d`. `PYTEST_ADDOPTS="-k 'test_layer_gcp or test_layer_common'" pre-commit run blueprint-tests --all-files` : `38 passed, 367 deselected`. Vert d'emblée ; rouge prouvé par injection (E18-2).
- [x] T008 [US1] Corriger dans le blueprint toute différence que T007 trouve hors des valeurs de la spec, ou noter en E18 qu'il n'y en a aucune. Dépend de : T007. Étape : 18. Porteur : [QA], avec [DEV] si le blueprint change. Trace : FR-003, FR-004.
  Preuve : aucune différence hors des valeurs de la spec, blueprint inchangé (E18-3).

### Étape 19, partie B : démarrage court (RS-01)

- [x] T009 [US1] (faite le 2026-12-03 : rouge `4ccb508`, script absent ; faux `task`, `kubectl`, `curl`, `kind` et `docker` dans `tests/ci/fakes/boot/` ; dix-huit appels) Écrire en rouge `tests/ci/boot-render-test.sh`, sans cluster, avec de faux `task`, `kubectl` et client HTTP placés en tête du `PATH` : `scripts/ci/boot-render.sh <rendu> <combinaison>` refuse un dossier qui n'est pas un rendu ; lance `task up` sans `PROFILE` ; en cas d'échec, nomme la combinaison, l'étape (`up`, `pods`, `healthz`) et le pod ou la route ; appelle `task down` dans tous les cas. Étape : 19. Porteur : [OPS]. Trace : FR-002, FR-015 ; RS-01.
- [x] T010 [US1] (faite le 2026-12-03 : vert `1b7a14d` ; le test échoue sur cinq défauts injectés : `PROFILE` transmis, `task down` oublié, port en dur, pod terminé compté, garde retirée ; lancé par le job `static`) Écrire `scripts/ci/boot-render.sh` jusqu'au vert de T009 : garde et HOME jetable repris de `local/tests/e2e/run.sh` du golden, `task up`, attente des pods prêts, 200 sur `/api/healthz` à travers la passerelle (port de `local/tasks/local.yml`), liste des pods non prêts en cas d'échec, `task down` par `trap`. Dépend de : T009. Étape : 19. Porteur : [OPS]. Trace : FR-002, FR-015.
- [x] T011 [US1] (faite le 2026-12-03 : rouge `4837ad6`, vert `e7536da` ; 30 min par job ; vert en CI seulement après la fusion de T003, E19-11) Ajouter à `.github/workflows/blueprint-matrix.yml` les jobs `matrix-boot (local-lite)`, `matrix-boot (local-standard)` et `matrix-boot (both-lite)` : action `render-combination`, Task de `tests/tools/install.sh`, `scripts/ci/boot-render.sh`, délai par job ; étendre `tests/ci/matrix-workflow-test.sh` à leurs noms (rouge d'abord). Dépend de : T005, T010, T003 en fusion de fin de lot. Étape : 19. Porteur : [OPS]. Trace : FR-002 ; D24.

**Checkpoint** : US1 testable seule : les trois démarrages et les deux preuves d'identité tournent.

---

## Phase 4 : User Story 2, un seul verdict exigé sur `main` (P1)

**Goal** : le job `blueprint-matrix` rend le verdict de toutes les parties et le ruleset l'exige.

**Independent Test** : `bash tests/ci/matrix-verdict-test.sh` couvre chaque ligne de [contracts/matrix-verdict.md](contracts/matrix-verdict.md).

### Étape 19, partie C : verdict et ruleset (D24)

- [x] T012 [US2] (faite le 2026-12-03 par [OPS], E19-1 : rouge `6403f56` ; quinze cas du verdict, forme du job, ruleset ; `e2e-split-test.sh` attend le nom du contrôle en tête de chaque message, quatorze contrôles ajoutés ; lancé par le job `static`) Écrire en rouge `tests/ci/matrix-verdict-test.sh` : chaque ligne du tableau de `contracts/matrix-verdict.md` (toutes vertes ; une partie `failure`, `cancelled` ou absente ; parties sautées sur une PR de documentation ; parties sautées sans raison ; `changes` en échec) ; forme du workflow (job `blueprint-matrix`, `if: always()`, `needs:` sur chaque partie et `changes`, aucune partie de ce nom) ; `.github/rulesets/main.json` exige `blueprint-matrix`. Mettre à jour `tests/ci/e2e-split-test.sh` pour qu'il attende des messages nommés par le contrôle (`e2e-lite` ou `e2e-standard`). Étape : 19. Porteur : [QA]. Trace : FR-006, FR-015 ; D24.
- [x] T013 [US2] (faite le 2026-12-03 : vert `80513b3` ; le test échoue sur huit défauts injectés) Écrire `scripts/ci/matrix-verdict.sh` ; donner à `scripts/ci/e2e-verdict.sh` le nom du contrôle en argument et mettre à jour ses appels dans `.github/workflows/golden-saas-b2b.yml` ; ajouter le job de verdict `blueprint-matrix` au workflow. T012 au vert. Dépend de : T012, T011. Étape : 19. Porteur : [OPS]. Trace : FR-006, FR-015.
- [x] T014 [US2] (faite le 2026-12-03 : `80513b3` ; `gcp-on-kind` et `integration_id` 15368 sur décision du DSI, E19-2 et E19-3 ; T006 close sans objet ; application en ligne : T035) Ajouter `{"context": "blueprint-matrix"}` à `.github/rulesets/main.json`, et `{"context": "gcp-on-kind"}` si T006 conclut qu'il ne bloque pas une PR de documentation ; sinon, noter en E19 ce qu'il faut d'abord. Bloquée jusqu'à : T006. Dépend de : T013. Étape : 19. Porteur : [OPS]. Trace : FR-003, FR-007.

**Checkpoint** : le verdict existe et le fichier du ruleset l'exige ; l'application en ligne attend T035.

---

## Phase 5 : User Story 3, mettre à jour un projet de N à N+1 (P1)

**Goal** : `celian update` tient [contracts/cli-update.md](contracts/cli-update.md), et la CI rejoue une mise à jour à chaque PR.

**Independent Test** : `PYTEST_ADDOPTS="-k update" pre-commit run cli-tests --all-files`, puis la partie `matrix-update`.

### Étape 17 : `celian update` (D26)

- PR : `feat(cli): update a generated project from blueprint N to N+1`

- [x] T015 [US3] Écrire en rouge les tests de génération G1 à G6 de R2, Q7 (`specs/003-validation-pipeline/research/r2-mise-a-jour.md`) dans `tests/cli/test_generate_answers.py` : `_src_path` égal à `https://github.com/Endikk/CELIAN.git` ; `_commit` à 40 caractères hexadécimaux ; aucun chemin du poste dans `.copier-answers.yml` ; `GIT_DIR` absent de l'environnement de Copier ; aucun accès réseau pendant la génération (protocole `file` seul). Réécrire en conséquence `tests/blueprint/test_golden_equals_render.py:60-74` et `tests/cli/test_packaging.py:101`. Étape : 17. Porteur : [DEV]. Trace : FR-011 ; D26, RS-05. Preuve : rouge en `2d2a8d7`, 9 échecs avec `PYTEST_ADDOPTS="-k test_generate_answers" pre-commit run cli-tests --all-files` et 2 avec `-k "answers_file_points or answers_file_and_the_lock"` sur `blueprint-tests` ; `test_packaging.py:101` passé à T017 (E17-1).
- [x] T016 [US3] Écrire le contexte Git de RS-05 dans un module de `cli/src/celian/` partagé par `generate` et `update` (redirection `url.<clone>.insteadOf`, `protocol.allow=never` avec exception `file`, configuration Git du poste isolée, cache de Copier jetable, `GIT_DIR` retiré par `local.env(...)` de plumbum, `core.abbrev=no`) et l'appliquer à `cli/src/celian/generate.py`. T015 au vert. Dépend de : T015. Étape : 17. Porteur : [DEV]. Trace : FR-011 ; D26 ; ADR-020, ligne 61. Preuve : `53e9989`, module `cli/src/celian/git_context.py` ; les 9 tests de T015 verts, suite `cli-tests` 805 verts, `-k "test_golden_equals_render or test_layer_common or test_second_project"` 24 verts sur `blueprint-tests`.
- [x] T017 [US3] Écrire en rouge `tests/cli/test_update.py`, cas U1 à U28 de R2, Q7 : chaque contrôle avant de `contracts/cli-update.md` refuse avec son code et nomme le champ, rien n'est écrit ; N égal à N+1 rend 0 sans appeler Copier ; conflit `inline` rend 3 avec une ligne `conflict: <fichier>` ; marqueurs cherchés dans les seuls fichiers changés ; `*.rej` listés ; fichier modifié par l'équipe et supprimé par N+1 rendu en conflit avec la commande `git restore` ; `blueprint_sha` de `celian.lock.yaml` réécrit ; spec refusée à N+1 rend 1. Étape : 17. Porteur : [DEV]. Trace : FR-008, FR-009 ; D26. Preuve : rouge en `dc3830f`, 66 échecs avec `-k "test_update or test_packaging or test_no_cloud_no_secret"` sur `cli-tests`, et `test_update_accepts_the_golden_render_and_has_nothing_to_do` rouge sur `blueprint-tests`.
- [x] T018 [US3] Écrire `cli/src/celian/update.py` et brancher `celian update` dans le point d'entrée de la CLI, jusqu'au vert de T017, selon `contracts/cli-update.md`. Dépend de : T016, T017. Étape : 17. Porteur : [DEV]. Trace : FR-008, FR-009. Preuve : `82c5c0e` ; les 83 tests visés verts, suite `cli-tests` 869 verts, `-k test_golden_equals_render` 9 verts sur `blueprint-tests`.
- [x] T019 [US3] Écrire le complément du 2026-12-03 de `docs/adr/ADR-002-moteur-templates.md` : forme de `_src_path` et de `_commit`, contexte Git, code 3 qui étend D9, `_skip_if_exists` et `src/front/package.json` (R-11). Dépend de : T018. Étape : 17. Porteur : [ARCHI]. Trace : FR-008 à FR-011 ; D26. Fait le 2026-12-03 par le DSI, sur le texte proposé par [DEV] à l'étape 17 ; le contrat suit E17-8 et E17-9, acceptés.

### Étape 19, partie D : épreuve de mise à jour (RS-06)

- [x] T020 [US3] (faite le 2026-12-03 : rouge `2da3dc9`, vert `b3d32f0` ; faux interpréteur de la CLI `tests/ci/fakes/update/python` ; le test échoue sur cinq défauts injectés ; tourne pour de bon après la fusion de T018, E19-9 et E19-10) Écrire `scripts/ci/update-trial.sh`, volets synthétique et réel de RS-06 : clone en `fetch-depth: 0` ; synthétique, N le commit testé, N+1 un commit local qui réécrit la ligne 1 de `blueprints/saas-b2b/Taskfile.yml.jinja`, projet généré en N et commité, mêmes ligne de `Taskfile.yml` et `README.md` modifiées, `celian update` attendu à 3 avec `conflict: Taskfile.yml`, `README.md` conservé, résolution scriptée, puis `tests/run-static.sh` vert ; réel, de `HEAD^1` à `HEAD`, attendu à 0. Ajouter le job `matrix-update` au workflow et à `tests/ci/matrix-workflow-test.sh` (rouge d'abord). Noter en E19 ce que donne `HEAD^1` sur `pull_request`. Dépend de : T018, T005. Étape : 19. Porteur : [OPS]. Trace : FR-010, SC-004 ; RS-06.

**Checkpoint** : la mise à jour se rejoue à chaque PR, conflit compris.

---

## Phase 6 : User Story 4, un projet sans renvoi mort ni appel absent (P2)

**Goal** : aucun lien relatif mort, aucun appel absent, aucune variable jamais affectée dans les cinq rendus.

**Independent Test** : `test_render_links` et `test_render_calls` verts sur les cinq rendus.

### Étape 16 : liens et appels (D27, D28)

- PR : `fix(blueprint): no dead link and no missing call in any render`

- [x] T021 [P] [US4] (faite le 2026-12-03 : rouge prouvé au commit 1427ca8 avec `PYTEST_ADDOPTS="-k 'test_render_links'"`, 8 échecs sur 20, sur de vrais rendus de la CLI : les 6 liens morts de R3, 2.1 sur `both-lite`, `both-standard` et `gcp-only`, aucun sur les rendus `local-*`, et les renvois en chemin sur les cinq rendus ; vert après T024, voir E16-4 et E16-5) Écrire en rouge `tests/matrix/test_render_links.py`, sur les cinq rendus : tout lien Markdown relatif mène à un fichier du rendu, et son ancre existe ; tout renvoi en forme de chemin vers un document de CELIAN est un lien absolu vers `https://github.com/Endikk/CELIAN` à un SHA de 40 caractères. Rouge attendu sur les rendus avec `gcp` : 6 liens morts dans le golden (R3, 2.1). Étape : 16. Porteur : [DEV]. Trace : FR-013 ; D27, RS-07.
- [x] T022 [P] [US4] (faite le 2026-12-03 : rouge prouvé au commit 1427ca8 avec `PYTEST_ADDOPTS="-k 'test_render_calls and not never_assigned'"`, 4 échecs sur 17 : les 7 appels de scripts `standard` de chaque rendu `lite`, 3 scripts de `tests/scan/` sans appelant en `gcp-only` (`e27-pulled-images.sh`, `scan-images.sh`, `image-classes.sh`), et l'option `kind` d'`install.sh` en `gcp-only`, contrôle ajouté pour le volet `install.sh` de T025 ; vert après T025 sauf les appels `lite`, voir E16-2 et E16-8) Écrire en rouge `tests/matrix/test_render_calls.py`, sur les cinq rendus : tout appel de script en position de commande (`bash <chemin>`, `source`, `.`) mène à un fichier présent ; chaque script de `tests/scan/` a un appelant. Rouge attendu en `lite` (appels de scripts `standard`, corrigés par l'étape 15) et en `gcp-only` (`e27-pulled-images.sh` sans appelant). Étape : 16. Porteur : [DEV]. Trace : FR-012 ; D28, RS-08.
- [x] T023 [US4] (faite le 2026-12-03 : contrôle dans `tests/matrix/test_render_calls.py`, lancé par la partie statique avec `CELIAN_MATRIX_TOOLS=1`, choix en E16-1 ; rouge prouvé au commit 1427ca8 avec `CELIAN_MATRIX_TOOLS=1 PYTEST_ADDOPTS="-k 'test_no_script_reads_a_variable_that_is_never_assigned'"` : 3 `SC2154` dans `tests/scan/scan-images.sh` de `gcp-only` (`app_script`, `exception_files`, `refs`), confirmés sur un vrai rendu ; vert après T025) Ajouter à la partie statique un contrôle shellcheck des scripts du rendu qui échoue sur `SC2154`, d'abord en rouge sur le rendu `gcp-only` (`scan-images.sh`, trois variables jamais affectées, R3, 3.4). Le contrôle vit dans `tests/run-static.sh` du blueprint ou dans l'action `render-combination` : choix noté en E16. Étape : 16. Porteur : [DEV]. Trace : FR-012 ; D28.
- [x] T024 [US4] (faite le 2026-12-03 : commit 32a4df0 ; liens vers CELIAN au commit `5c6f9c08578e21b0308c7bcdd89352c09b49cd71`, posé une fois en tête de `docs/blueprint.md.jinja` ; ancre de `gcp/README.md:130` vers `../docs/blueprint.md#démontage-en-deux-temps` ; `test_render_links` vert sur les cinq rendus, 79 tests verts avec `test_rendered_markdown`, `test_layer_common` et `test_neutral_text` ; deux chemins du catalogue en plus des neuf renvois, E16-4 ; golden non régénéré, E16-3) Corriger les liens : les neuf renvois en forme de chemin de `blueprints/saas-b2b/docs/blueprint.md` deviennent des liens absolus vers le dépôt public à un SHA constant posé une fois ; l'ancre de `gcp/README.md:130` du rendu est corrigée à sa source dans le blueprint. T021 au vert. Dépend de : T021. Étape : 16. Porteur : [DEV]. Trace : FR-013 ; D27.
- [x] T025 [US4] (faite le 2026-12-03 : commits 1ad959f et 8ff96e6 ; la condition porte sur les dossiers `tests/{% if 'local' in targets %}scan{% endif %}/` et `tests/static/{% if 'local' in targets %}fakes{% endif %}/`, si bien qu'un rendu `gcp-only` n'a plus de dossier `tests/scan/` vide ; `test_render_calls` vert sur les cinq rendus avec `CELIAN_MATRIX_TOOLS=1`, sauf les appels `lite` (E16-2), dont `SC2154` en `gcp-only` ; `test_inventory`, `test_inventory_render`, `test_template_hygiene` et `test_neutral_text` verts ; `test_the_path_tests_pass_on_the_render` vert sur les cinq rendus avec `CELIAN_MATRIX_TOOLS=1` (25 min, avant le déplacement du dossier, qui ne change aucun fichier rendu) ; le rendu de `golden.yaml` ne change pas pour ces fichiers ; `.betterleaks.toml` et `.betterleaks.toml.jinja` ne nomment aucun des chemins renommés) Corriger E14-11 : `tests/scan/scan-images.sh`, `tests/scan/e27-pulled-images.sh`, `image-classes.sh` et `tests/static/fakes/` deviennent conditionnels à `local` ; S26 sort leurs chemins de sa boucle de présence (ligne 74 au 2026-12-03) ; le commentaire de `Taskfile.yml.jinja:23-26` passe sous `local` ; `blueprints/saas-b2b-inventory.yaml` reçoit `when_targets: [local]` pour ces fichiers ; l'option `kind` de `tests/tools/install.sh` cesse de lire un fichier absent en `gcp-only`. T022 et T023 au vert, sauf les appels `lite` qui attendent l'étape 15. Dépend de : T022, T023. Étape : 16. Porteur : [DEV]. Trace : FR-012 ; D28.

**Checkpoint** : US4 testable seule, une fois l'étape 15 fusionnée pour les rendus `lite`.

---

## Phase 7 : User Story 5, Renovate sur le blueprint (P3)

**Goal** : une première PR de Renovate sur le blueprint, menée au bout.

**Independent Test** : la PR de Renovate est fusionnée ou refusée avec sa raison, golden régénéré.

- [x] T026 [P] [US5] Rendre le verdict écrit de RS-09 dans `docs/securite/renovate-installation.md` : relire à la source la politique de confidentialité de Mend et le périmètre de `minimumReleaseAge` sur docs.renovatebot.com, datés ; comparer l'app hébergée et Renovate auto-hébergé avec une GitHub App créée par le propriétaire (jamais un PAT classique) ; recommander une option, installation sur ce seul dépôt, conditions. Étape : 22. Porteur : [SECU]. Trace : FR-014 ; RS-09 ; ADR-016.
- [ ] T027 [US5] Choisir l'option et installer Renovate sur le seul dépôt CELIAN. Bloquée jusqu'à : T026 et la décision de Lucas. Porteur : Lucas. Trace : FR-014.
- [ ] T028 [US5] Suivre la première PR de Renovate sur un fichier du blueprint : régénérer le golden dans cette PR (D15), CI verte, fusion ou refus avec sa raison noté en E22 ; ne jamais cocher le tableau de bord. Bloquée jusqu'à : T027. Porteur : DSI. Trace : SC-008 ; D15, ADR-016.

---

## Phase 8 : Polish et sujets transverses

- [x] T029 [P] Rechercher, en lecture seule, un contournement sourcé au secret `cache-auth` sans version tant que le provider `google` n'a pas `google_memorystore_auth_token` (E5a-33) ; écrire `specs/003-validation-pipeline/research/r5-jeton-cache-gke.md`, daté, avec les options et ce qu'elles coûtent ; aucun `gcloud`, aucun `tofu`. Étape : 20. Porteur : [OPS]. Trace : RS-10 ; décision de Lucas du 2026-12-03.
- [x] T030 [P] Passer en `blocking: true` les trois champs ouverts d'`identity` sur `gcp` (`parcours-reel`, `ressources-opentofu`, `acces-noeuds-prives`) dans `catalog/identity.yaml`, avec leur `blocking_reason` ; noter dans `docs/adr/ADR-022-catalogue-version-2.md` cette décision et celle sur E5a-13 (le chart `valkey` reste `foundation`) ; `catalog-check` 0 erreur ; aucun rendu ne change (`golden-render` sans diff). Étape : 21. Porteur : [ARCHI]. Trace : FR-016 ; E5a-36, E5a-13, décisions de Lucas du 2026-12-03.
- [ ] T031 Relire le lot des étapes 15 à 21 en une passe : diffs, permissions des workflows, actions figées par SHA, contexte Git de `update`, aucun secret ; dire si un projet `gcp-only` sans scan d'images est acceptable (RS-08) ; verdict écrit en E22. Dépend de : T003 à T030 sauf T027 et T028. Étape : 22. Porteur : [SECU]. Trace : principe IX ; RS-08.
- [ ] T032 Fusionner les branches du lot, vérifier les renommages contre `.betterleaks.toml`, régénérer le golden une seule fois, lancer les tests visés de chaque étape, pousser, ouvrir la PR, corriger la CI une seule fois. Dépend de : T031. Étape : 23. Porteur : DSI. Trace : SC-001.
- [ ] T033 SC-003 : sur une branche d'essai, casser un fichier que seul `local-lite` contient ; vérifier que seule la partie `local-lite` échoue et que le verdict la nomme ; noter en E23 ; fermer la branche sans fusion. Dépend de : T032. Étape : 23. Porteur : DSI. Trace : SC-003.
- [ ] T034 SC-007 : relever la durée de chaque partie sur trois runs verts et l'écrire dans `specs/003-validation-pipeline/matrix-timing.md`, avec les échecs réseau comptés à part ; proposer la cible de durée. Dépend de : T032. Étape : 23. Porteur : DSI. Trace : SC-007.
- [ ] T035 Lancer `scripts/github/apply-settings.sh` après la fusion. Dépend de : T032. Étape : 24. Porteur : Lucas. Trace : FR-007.
- [ ] T036 Comparer le ruleset en ligne au fichier `.github/rulesets/main.json` (contrôles exigés identiques, `blueprint-matrix` compris). Dépend de : T035. Étape : 24. Porteur : DSI. Trace : SC-002.
- [ ] T037 Mettre à jour `ROADMAP.md` et écrire le rapport de la GATE 4 après les contrôles de la mémoire `celian-gate-checks` (ruleset en ligne, travail d'agent non poussé, renommages sous exception). Dépend de : T033 à T036. Porteur : DSI. Trace : SC-001 à SC-009.

---

## Dependencies & Execution Order

- Setup (T001) d'abord, après la fusion de #132.
- Foundational : l'étape 15 (T002, T003) et la partie A de l'étape 19 (T004, T005) en parallèle.
- US1 : T006 et T007 en parallèle tout de suite ; T009 à T011 après T005, et T011 a besoin de T003 à la fusion.
- US2 : après T011 ; T014 attend T006.
- US3 : T015 à T019 tout de suite, en parallèle des autres étapes ; T020 après T018 et T005.
- US4 : T021 à T025 tout de suite ; les appels `lite` passent au vert après la fusion de l'étape 15.
- US5 : T026 tout de suite ; T027 et T028 attendent Lucas.
- Polish : T029 et T030 tout de suite ; T031 après les étapes 15 à 21 ; T032 à T037 dans l'ordre.

### Parallel Opportunities

Au lancement, sept agents dans sept worktrees :

```text
[DEV]    étape 15 : T002, T003
[DEV]    étape 16 : T021 à T025
[DEV]    étape 17 : T015 à T019 (T019 par [ARCHI] en fin d'étape)
[QA]     étape 18 : T006 à T008
[OPS]    étape 19 : T004, T005, puis T009 à T014, T020
[OPS]    étape 20 : T029
[ARCHI]  étape 21 : T030
[SECU]   T026 dès le départ, T031 en fin de lot
```

## Implementation Strategy

- **MVP** : la phase 2 et US1. Elles corrigent le défaut du profil `lite` et prouvent le démarrage des rendus, ce que la GATE 4 demande d'abord.
- Puis US2, qui rend le verdict exigeable, et US3, qui couvre la mise à jour.
- US4 se livre dans le même lot. US5 dépend de Lucas et ne bloque pas la GATE 4.
- Un seul lot, une seule PR de fin de lot, une seule correction de la CI.

## Écarts relevés

### Étape 15

### Étape 16

- E16-1. T023, endroit du contrôle shellcheck : côté CELIAN, dans `tests/matrix/test_render_calls.py` (`test_no_script_reads_a_variable_that_is_never_assigned`, `--include=SC2154` sur chaque script shell du rendu). La partie statique le lance avec `CELIAN_MATRIX_TOOLS=1`, qui fait échouer le test sans shellcheck au lieu de le sauter : étape « Run the matrix tests of the combination » du job `blueprint-matrix` de `.github/workflows/ci.yml`. Le job `cli` le lance aussi quand shellcheck est sur le PATH. Pas dans `tests/run-static.sh` du blueprint : le projet rendu lance déjà tout shellcheck par son hook pre-commit (`ci.yml` du projet, job `pre-commit`) ; un contrôle de plus dans `task check` le doublerait et ajouterait shellcheck aux prérequis du poste et à `install.sh`, avec une archive et une somme à lire à la source. Pas dans l'action `render-combination` : elle n'existe pas sur cette branche (T005). À la fusion, la PR de l'étape 19 retire ce job de `ci.yml` : le DSI reporte les deux lignes (`tests/matrix/test_render_calls.py` dans la commande, `CELIAN_MATRIX_TOOLS: "1"`) dans chaque `matrix-static (<combinaison>)`. shellcheck sur `ubuntu-latest` : paquet apt `shellcheck` 0.11.0-2, image Ubuntu 26.04 20261122.9.1 (<https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2604-Readme.md>) ; `ubuntu-latest` désigne Ubuntu 26.04 (<https://github.com/actions/runner-images/blob/main/README.md>) ; les deux lus le 2026-12-03. C'est la lecture que E13-9 demandait ; le choix entre elle et `shellcheck-py` au verrou reste au DSI. À la fusion du lot (DSI, 2026-12-03), les deux lignes sont reportées dans les cinq parties statiques de `.github/workflows/blueprint-matrix.yml`.
- E16-2. Reste rouge, attendu : `test_every_call_leads_to_a_file_of_the_render[local-lite]` et `[both-lite]`, 7 appels chacun, tous dans `local/tasks/local.yml` du rendu : `:72` `flux.sh check`, `:75` `identity.sh check`, `:81` `flux.sh up`, `:86` `identity.sh database`, `:89` `identity.sh ready`, `:114` `access.sh`, `:136` `flux.sh suspend`. L'étape 15 les corrige (T003). La liste est celle de R3, 3.3, confirmée sur de vrais rendus.
- E16-3. Golden non régénéré, comme demandé : `test_golden_equals_render` est rouge sur `docs/blueprint.md` et `gcp/README.md` (T024), et `test_layer_gcp.py::test_each_gcp_file_equals_the_golden_file` sur `gcp/README.md` pour `golden` et `gcp-only`. La régénération de l'étape 23 les remet au vert. Les fichiers de T025 rendent le golden à l'octet près : aucun autre fichier ne diffère.
- E16-4. Liens : R3 comptait neuf renvois en chemin dans `docs/blueprint.md`. Le test sur les vrais rendus les trouve, plus deux chemins du catalogue, `catalog/kubernetes-cluster.yaml` (`docs/blueprint.md`) et `catalog/secrets.yaml` (`gcp/README.md`). Ces deux-là deviennent le nom de la brique (`kubernetes-cluster`, `secrets`) et non un lien : S18 compare les sommes de kind de la page au catalogue de HEAD, et un lien à un commit fixé montrerait les anciennes sommes après une montée de kind. Commit retenu : `5c6f9c08578e21b0308c7bcdd89352c09b49cd71`, sur `main` (PR #131), base de cette branche ; le test lit chaque chemin lié à ce commit. Les liens visent la spécification 001, close, et `docs/adr/`, qui y porte ADR-001 à ADR-023, toutes celles que la page cite. Le commit se change en une ligne du gabarit ; le test refuse deux commits dans un rendu. La phrase de `gcp/README.md:130` qui renvoyait au « README du projet » pour `k8s/values/` dit désormais « cette même page » : même cause (D5), le `README.md` du projet n'en parle plus.
- E16-5. Dans un clone superficiel (le job `cli` prend `fetch-depth: 1`), le commit des liens est absent : le test lit alors les chemins dans l'arbre de travail de CELIAN, et le message le dit. La lecture au commit tourne sur le poste et dans tout job qui a l'historique.
- E16-6. Trouvé en plus : tout shellcheck, celui du hook du projet rendu, sur les vrais rendus. Seul `both-standard` passe. La CI `pre-commit` du projet échouerait sur `local-lite` (SC2043 dans `local/tests/static/s39-images-checks.sh` et `tests/static/s08-schemas.sh`, SC2034 `install_file` dans `tests/static/s09-kustomize-versions.sh`), `local-standard` (SC2043 de `s08`), `both-lite` (SC2043 de `s39`, SC2034 de `s09`) et `gcp-only` (SC2041 et SC2034 `catalog`, `checks` dans `tests/static/s18-readme.sh` ; SC2034 `in_celian`, `pass_line` dans `tests/static/s26-scan-policy.sh`, en plus des trois SC2154 corrigés ici). Hors FR-012, qui ne vise que SC2154, et non corrigé ici. Proposition : une étape qui fait tourner dans la partie statique le hook `shellcheck` du rendu lui-même, puis corrige les gabarits. À trancher par le DSI.
- E16-7. Textes faux hors liens, non corrigés ici : en `gcp-only`, `docs/blueprint.md` dit que le job `scan-images` tourne « dans CELIAN et dans ce projet » et compte `e2e-lite`, `e2e-standard` et `scan-images` parmi les jobs du projet, qui n'a ni `e2e.yml` ni scan d'images ; en `local-lite`, la page nomme `local/tests/e2e/e32-guided-tour.sh`, `local/gitops/` et `local/vendor/flux/`, absents du rendu. Le premier rejoint la question de RS-08 pour [SECU] : avec cette étape, un projet `gcp-only` n'a plus aucun script de scan. Le second relève de l'étape 15.
- E16-8. Portée du test des appels : il lit les chemins écrits en clair, depuis la racine, `$root`, `$here`, `$(dirname -- "${BASH_SOURCE[0]}")`, une variable affectée une fois dans le fichier, et la forme `here="${BASH_SOURCE[0]}"` suivie de `${here%/*}`. Il ne lit pas une variable de boucle, `$RUNNER_TEMP`, un argument, ni une variable posée par une bibliothèque sourcée. Il ignore le texte entre guillemets simples, le texte entre guillemets doubles hors `$(...)`, les commentaires et les here-documents ; après `--`, seuls `bash` et `sh` comptent (`git ls-files -- .` n'est pas un appel). Le volet `install.sh` de T025 a son propre test, `test_the_installer_offers_kind_only_with_the_local_target`, ajouté au commit rouge. Le commit c554149 corrige la lecture d'une substitution `$(...)` sans guillemets en premier argument, que son espace intérieur coupait en deux ; le résultat sur les cinq rendus ne change pas.
- E16-9. `specs/002-blueprint-spec-cli/golden-inventory.md:70` range encore `scan-images.sh` et `e27-pulled-images.sh` parmi les fichiers communs toujours présents. Ce document d'analyse de la spécification 002, close, n'est pas modifié ; l'inventaire `blueprints/saas-b2b-inventory.yaml`, qui fait foi pour les tests, porte `when_targets: [local]`.

### Étape 17

- E17-1 : `tests/cli/test_packaging.py:101` est réécrit avec U28 dans le rouge de T017, et non dans celui de T015 : il attend la commande `update` (T018), alors que T016 devait mettre T015 au vert.
- E17-2 : `core.abbrev=no`, constaté. Mesure du poste du 2026-12-03, git 2.54.0 : `git describe --tags --always` rend 40 caractères sans étiquette, et `v0.1.0-1-g<40 hex>` un commit après une étiquette. La page de `git describe` ne cite pas le réglage ; celle de `git config` dit « no abbreviation is made » (<https://git-scm.com/docs/git-config>, page de Git 2.56.1, lue le 2026-12-03). G2 (`test_the_commit_in_the_answers_file_is_the_full_sha_of_the_lock`, `test_after_a_tag_the_commit_names_the_tag_and_the_full_sha`) le tient sur le git des runners Linux du job `cli`, à la première CI du lot. S'il casse, repli de R2, Q4 : `[0-9a-f]{7,40}`.
- E17-3 : suppression silencieuse par `_remove_old_files`, constatée par U22. Quand N+1 supprime un fichier que le projet a modifié, `run_update` revient sans exception, le fichier a disparu, `git diff --diff-filter=U` est vide, et il n'y a ni marqueur ni `.rej`. La CLI rend N dans un dossier temporaire, compare le blob de `HEAD` à celui du rendu, et sort `conflict: <fichier>: removed by the blueprint, changed by the project` avec `git restore --source=HEAD -- <fichier>`.
- E17-4 : sous un `GIT_DIR` hérité (avec `GIT_WORK_TREE` et `GIT_INDEX_FILE`), Copier 9.19.1 n'échoue pas avec « Unknown revision » comme le note l'ADR-020 : il ne voit plus de dépôt Git dans le blueprint, rend son arbre de travail, n'écrit pas `_commit`, et ignore le SHA demandé sans erreur (rouge de G3). Le contexte retire désormais ces variables de l'environnement de plumbum et de celui du processus.
- E17-5 : dunamai, que Copier appelle pour la version pendant une mise à jour, lance Git avec `os.environ` et non avec l'environnement de plumbum. Le contexte en retire `GIT_DIR`, `GIT_WORK_TREE` et `GIT_INDEX_FILE` par leur nom : `test_no_environment_variable_that_evokes_a_secret_is_read` refuse une boucle sur `os.environ`. Les autres `GIT_*` du processus atteignent encore dunamai, qui ne fait que lire dans un worktree temporaire.
- E17-6 : `git_context.py` importe plumbum, dépendance de Copier, non déclarée dans `cli/pyproject.toml`. Si une version de Copier cessait de lancer Git par plumbum, le contexte ne l'atteindrait plus ; G3 et G5 le verraient. La déclarer change le verrou : décision du DSI.
- E17-7 : le chargeur strict de la spec refuse une chaîne qui finit par un saut de ligne, et les textes C4 de `.copier-answers.yml` en finissent tous. `strict_yaml.load_document` fait la même passe sans cette règle, pour `.copier-answers.yml` et `celian.lock.yaml`. G6 l'avait d'abord vérifié avec `load_spec` : l'assertion est devenue `test_update_accepts_the_golden_render_and_has_nothing_to_do`, dans T017. La limite de 64 Kio tient pour le fichier de réponses du golden.
- E17-8 : marqueurs de conflit. Le contrat prend la liste de `git status --ignored` ; la CLI ne lit que les fichiers changés non ignorés, sinon un `node_modules` ignoré serait lu en entier. Les `.rej` sont cherchés ignorés compris. Les conflits que Copier écrit sont dans l'index (contrôle 1), ignorés ou non.
- E17-9 : `celian.lock.yaml` est réécrit en entier à N+1 (le SHA et les briques résolues que reçoit Copier), et pas seulement `blueprint_sha` : sinon il décrirait la résolution de N sur un projet rendu avec celle de N+1. L'en-tête devient « Written by `celian generate` and `celian update` ». À confirmer par [ARCHI] dans le contrat.
- E17-10 : `update.py` entre dans `WRITING_MODULES` de `tests/cli/test_no_cloud_no_secret.py` (il écrit le verrou et rend N dans un dossier temporaire). `git_context.py` n'écrit rien : le cache temporaire de Copier est créé par `copier_run.py`.
- E17-11 : le job `blueprint-matrix` de `ci.yml` clone en profondeur 1. Copier clone maintenant l'adresse publique par son cache miroir (`git clone --mirror`), redirigée vers ce clone superficiel. Essai du poste du 2026-12-03 : Git passe par le transport `file`, le miroir est superficiel mais porte `HEAD`, le worktree se crée. Pas encore vu sur les runners : la première CI du lot le dira.
- E17-12 : coût. Chaque appel à Copier fait un `git clone --mirror` local du clone ; une mise à jour en fait quatre (N et N+1, deux fois chacun), plus un rendu de N si un fichier a été supprimé. Non mesuré sur le vrai dépôt : SC-007.
- E17-13 : tests ajoutés à la liste de R2 : formes à étiquette de `_commit` (`v0.1.0`, puis `v0.1.0-1-g<sha>` après la mise à jour), étiquette posée après son commit, verrou absent ou sans SHA, réponses qui ne sont pas un dictionnaire, `GIT_DIR` hérité pendant `update`, plancher d'un outil.
- E17-14 : `cli/README.md` reçoit la section `celian update` et la forme de `_src_path` et `_commit`. [DOC] relit.
- E17-15 : les deux commits rouges passent avec `SKIP=cli-tests,blueprint-tests` : le hook `cli-tests` échoue sur le rouge par construction. Les commits verts passent avec `SKIP=blueprint-tests` seul.
- E17-16 : suite `blueprint-tests` complète sur `53e9989` (T016) : 391 verts en 25 min 44 s sur le poste, en concurrence avec deux autres étapes. Sur `82c5c0e` (T018), `-k "lock or answers or inventory_render or neutral or golden_equals or layer_common or matrix_combinations"` : 109 verts. La suite complète sur la tête de branche reste à la CI.

### Étape 18

- E18-1. `gcp-only` était déjà dans les `CASES` de `test_layer_gcp.py` depuis la spec 002 (T079) : seul `both-lite` s'y ajoute. La couche `gcp/` de `gcp-only` était donc déjà prouvée fichier par fichier ; il manquait `k8s/`, que Config Sync applique par `gcp/k8s/prod`. La substitution des valeurs passe de `test_layer_gcp.py` à `tests/blueprint/spec_values.py`, partagé avec `test_layer_common.py`.
- E18-2. Test vert d'emblée (`38 passed, 367 deselected`). Capacité d'échec prouvée sur des injections non committées, chacune retirée par `git checkout -- blueprints`. (a) `{% if profile == 'lite' %}# injected by T007, lite only` en fin de `gcp/k8s/bootstrap/root-sync.yaml.jinja` : seul `test_each_gcp_file_equals_the_golden_file[both-lite]` échoue, `1 differ, first: ['gcp/k8s/bootstrap/root-sync.yaml']`, `1 failed, 37 passed`. (b) `replicas` passé à 2 sans la cible `local` dans `k8s/base/api.yaml.jinja`, et la même ligne lite seulement dans `k8s/base/namespace.yaml.jinja` : seuls les cas `[gcp-only]` (`k8s/base/api.yaml`) et `[both-lite]` (`k8s/base/namespace.yaml`) de `test_each_k8s_file_equals_the_golden_file_with_the_values_of_the_spec` échouent, `2 failed, 36 passed`. Un premier essai de (a) laissait le saut de ligne hors de la condition et faisait échouer les trois rendus : faute de l'injection, pas du test.
- E18-3. T008 : aucune différence réelle. Seule différence hors substitution de valeurs : dans `gcp-only`, `k8s/base/api.yaml` et `k8s/base/gateway.yaml` perdent le texte de commentaire qui nomme `local/` (variable `targets`, R1, Q5). Le test l'accepte pour un fichier qui porte `targets` dans un rendu sans `local`, et seulement sur des lignes de commentaire. Sans cette tolérance, le cas `[gcp-only]` échoue sur ces deux fichiers et eux seuls (`2 differ, first: ['k8s/base/api.yaml', 'k8s/base/gateway.yaml']`) : elle sert, et ne couvre rien d'autre.
- E18-4. T006 non faite : l'agent [QA] de l'étape n'avait pas d'outil de lecture web, et `curl` et `wget` lui sont interdits. La page de GitHub reste à lire et à dater par un agent qui a cet outil, avant de donner un `if:` à `gcp-on-kind`.
- E18-5. RS-03 disait que `gcp-on-kind` dépend du filtre `changes`. Faux au 2026-12-03 : le job n'a ni `needs` ni `if:` (`.github/workflows/golden-saas-b2b.yml:471-496`). Il tourne sur toute PR, documentation comprise, et ne reste jamais en attente ; un échec d'E16 bloquerait en revanche une PR de documentation. À trancher par le DSI pour T014 : l'exiger tel quel, ou lui ajouter le filtre `changes` avec `always()` dans un verdict, comme `e2e-lite`.
- E18-6. Le docstring de `test_layer_gcp.py` disait que le golden tient `PROJECT_ID`, `<REGION>` et `OWNER/REPO` : faux depuis T094 (l'inventaire donne `celian-golden-example`, `europe-west9`, `celian-owners/saas-b2b`). Corrigé au passage, la liste vit dans `spec_values.py`.

### Étape 19

- E19-1. T012 est marquée [QA] ; [OPS] l'a faite dans cette branche, sur consigne du DSI, avec le reste de l'étape. Rouge au commit de test seul (`6403f56`), vert avec T013 et T014 (`80513b3`).
- E19-2. Décision du DSI du 2026-12-03 : `gcp-on-kind` entre au ruleset sans attendre T006, close sans objet (E18-5, sur l'autre branche). Le job n'a ni `needs` ni `if:` : il tourne sur chaque PR et n'est jamais sauté. Les lignes que cite la décision (471-496) ont bougé : le job commence maintenant ligne 499 de `golden-saas-b2b.yml`, après les quatre étapes de test ajoutées au job `static`. Son commentaire le dit désormais contrôle exigé.
- E19-3. Décision du DSI du 2026-12-03, sur demande de [SECU] (P2 de `docs/securite/renovate-installation.md`, autre branche) : chacun des treize contrôles exigés porte `"integration_id": 15368`, l'app GitHub Actions. Champ facultatif, « The optional integration ID that this status check must originate from » (<https://docs.github.com/en/rest/repos/rules>, lu le 2026-12-03). Les treize contextes sont bien des jobs de workflows (`ci.yml`, `secrets.yml`, `golden-saas-b2b.yml`, `blueprint-matrix.yml`), vérifié par grep. `scripts/github/apply-settings.sh` envoie le fichier tel quel (`gh api --input`), lu. `e2e-split-test.sh` et S26 cherchent `"context": "<nom>"` en sous-chaîne et acceptent le champ ; `matrix-verdict-test.sh` exige l'identifiant sur la ligne qui suit chaque contexte.
- E19-4. Les parties statiques sautent aussi sur une PR de documentation, comme le veulent T005 et le contrat ; R3, 1.2 proposait qu'elles tournent toujours. Avec la règle de `changed-code.sh`, trois fichiers `.md` du blueprint comptent comme documentation : `blueprints/README.md`, `blueprints/saas-b2b/.github/pull_request_template.md` et la page `budget/README.md` de la couche `gcp`. Une PR qui ne touche qu'eux saute la matrice. S18 vérifie les liens vers `gcp/budget/README.md` : sa suppression seule passerait la matrice, mais pas `golden-render` ni `cli`, qui restent sans filtre. À trancher par le DSI : garder la règle, ou compter `blueprints/**` comme du code. Tranché par le DSI le 2026-12-03 : tout fichier de `blueprints/saas-b2b/` compte comme du code, `.md` compris, parce qu'il est rendu dans le projet ; `blueprints/README.md`, jamais rendu, reste de la documentation. Test rouge puis correction de `scripts/ci/changed-code.sh` à l'intégration.
- E19-5. L'action composite reçoit la version et la somme de kubectl en entrées, lues par `${{ env.* }}` dans `with:` (contexte `env` permis dans `jobs.<job_id>.steps.with`, <https://docs.github.com/en/actions/reference/workflows-and-actions/contexts>, lu le 2026-12-03), et pose `UV_PYTHON` sur son étape. Aucune page lue le 2026-12-03 ne dit qu'une étape d'action composite hérite de l'`env` du workflow ; d'où des valeurs explicites.
- E19-6. Les parties de démarrage installent Task par l'installeur du golden (entrée `tools: task` de l'action), comme les autres jobs de CELIAN, pas par `tests/tools/install.sh` du rendu.
- E19-7. « `task down` dans tous les cas » (T009) se lit : dès que `task up` a tourné. Un dossier qui n'est pas un rendu, ou un refus de la garde, ne lance rien et ne retire rien : un `task down` après un refus de la garde retirerait l'environnement qu'elle protège. Un `task down` en échec rend la partie rouge, étape `down`.
- E19-8. `boot-render.sh` lit `/api/healthz` avec curl sur le runner, comme `scripts/ci/install-kind-kubectl.sh`, vers `127.0.0.1:<port>` sous `Host: localhost`, comme `app.sh`. Options lues dans <https://curl.se/docs/manpage.html> le 2026-12-03 (`--write-out` et `http_code`, `--max-time`, codes 7 et 28). Les pods se lisent par le jsonpath de <https://kubernetes.io/docs/reference/kubectl/jsonpath/> (lu le 2026-12-03) ; un pod en phase `Succeeded` compte comme terminé, pas comme en échec. Les noms du cluster et du kubeconfig viennent de `local/scripts/lib/local-env.sh` du rendu, source dans le script.
- E19-9. `update-trial.sh` est écrit contre `contracts/cli-update.md`, sans `celian update` (T018, `feat/p4-s17-update`). Ce que le script suppose du contrat : options `--blueprint-ref`, `--schema`, `--catalog` ; lignes `conflict: <fichier>` sur la sortie d'erreur ; code 3 ; `blueprint_sha` de `celian.lock.yaml` réécrit, entre guillemets ou non. N+1 est un commit d'un clone local du checkout (un clone local copie tous les objets, <https://git-scm.com/docs/git-clone>, lu le 2026-12-03), et la CLI tourne depuis ce clone. La résolution garde le second côté de chaque bloc, celui de N+1 pour `git merge-file` (<https://git-scm.com/docs/git-merge-file>, lu le 2026-12-03, et R2, étiquettes `before updating` puis `after updating`) ; le script vérifie ensuite que la ligne 1 est celle de N+1, donc un ordre inverse échouerait en clair. Spec choisie : `golden.yaml`, le rendu le plus complet, pour les deux volets.
- E19-10. `HEAD^1` sur `pull_request` : le checkout est le commit de fusion, et son premier parent est la base, comme le job `changes` le suppose déjà. Non prouvé ici : le job écrit le nombre de parents de `HEAD`, et si `HEAD^1` égale la pointe de `origin/$GITHUB_BASE_REF` (variable posée sur `pull_request`, <https://docs.github.com/en/actions/reference/workflows-and-actions/variables>, lu le 2026-12-03). À lire au premier run, puis fermer le point de `research.md`. Risque : le volet réel rend `HEAD^1` avec la CLI, le catalogue et le schéma de `HEAD` ; une PR qui change à la fois `copier.yml` et les données peut le faire échouer sans défaut de la mise à jour.
- E19-11. Prouvé seulement au premier run de la CI : l'action composite (dont l'ajout au `PATH` par `GITHUB_PATH`), les cinq parties statiques déplacées, la durée des trois démarrages (30 min posées sur un ordre de grandeur, SC-007), l'accès réseau des builds (`npm ci`, NuGet, docker.io), le verdict sur de vrais résultats de `needs`, l'épreuve de mise à jour. Les démarrages `local-lite` et `both-lite` resteront rouges tant que T003 n'est pas fusionnée, et `matrix-update` tant que T018 ne l'est pas.
- E19-12. Restes hors périmètre, laissés tels quels : `tests/cli/test_renovate_patterns.py:33` saute le motif `/(^|/)action\.ya?ml$/` comme « no file yet », alors que `.github/actions/render-combination/action.yml` le sert maintenant ([DEV]) ; `specs/003-validation-pipeline/data-model.md:13` situe encore la matrice dans `ci.yml` ; le commentaire « 2560 MiB » de `golden-saas-b2b.yml` (R1) n'a pas changé.
- E19-13. Le ruleset du fichier ne s'applique qu'après la fusion (T035) : appliqué avant, `blueprint-matrix` resterait en attente sur toute PR. Les anciens contextes `blueprint-matrix (<combinaison>)` disparaissent ; aucun ruleset ne les nommait.

### Étape 20

- E20-1. Relevé par T029 ([r5-jeton-cache-gke.md](research/r5-jeton-cache-gke.md), J3, lue le 2026-12-03) : l'API de Memorystore refuse de supprimer le dernier jeton d'un utilisateur. Sans `deletion_policy = "ABANDON"` sur `google_memorystore_auth_token`, le démontage en deux temps bute sur le jeton avant l'instance. À porter dans la PR du jeton (T138 de la spec 001), avec une relecture [SECU] de `tofu_teardown.rego`.
- E20-2. La ressource du jeton est sur `main` du provider depuis le 2026-11-18, avec une source de données du même nom ; la dernière release reste 8.12.0 du 2026-11-17, sur GitHub comme sur le registre d'OpenTofu. `tofu_memorystore.rego` refuse déjà la source de données : rien à changer.
- E20-3. WebSearch indisponible dans la session : les issues ont été cherchées par l'API de recherche de GitHub, et les pages de Google lues par un outil qui résume. Les points restés sans source sont listés en fin de R5.

### Étape 21

- E21-1. Le schéma refuse `blocking_reason` sur un champ bloquant (`schema/catalog-entry.schema.json`, `if`, `then` et `else` de l'élément de `pending`), alors que la consigne demandait de la récrire. La clé est retirée des trois champs ; chaque raison, sous 200 caractères, sans nom de rôle ni « Lucas » (D20), s'écrit en commentaire YAML sous le champ. Aucune machine ne la lit, et la conséquence positive de l'ADR-022 « dit s'il bloque et pourquoi » ne vaut plus, pour le pourquoi, que pour les champs non bloquants. Suite : DSI ; si une raison lisible par machine est voulue, le schéma s'étend par un ADR.
- E21-2. `tests/cli/test_catalog.py` exigeait `blocking is False` pour ces trois champs (`CLOSED_BY_DECISION`). Ils en sortent pour `BLOCKING_BY_DECISION`, et `test_the_fields_that_stop_identity_platform_block_again` exige `blocking is True` sans raison. Ordre : le test d'abord, rouge sur le catalogue d'avant (3 échecs attendus, commit avec `SKIP=cli-tests`), puis le catalogue. Suite : DSI.
- E21-3. `catalog/README.md` disait « le catalogue n'en porte plus aucun » et « 36 champs ouverts, tous non bloquants », faux après T030, et « à confirmer par Lucas dans l'ADR-022 », périmé depuis la GATE 3. Les trois phrases sont corrigées. Le compte de 11 avertissements ne bouge pas : la cible `gcp` d'`identity` avait déjà son avertissement `pending`. Suite : aucune.
- E21-4. Le motif des trois raisons est vérifié dans le dépôt le 2026-12-03 : `google_identity_platform`, `google_apikeys_key` et `identitytoolkit` n'apparaissent que dans BENCH-012, ADR-013 et `catalog/identity.yaml`, jamais sous `blueprints/` ni `golden/`. Aucun rendu ne change : `_deduced` de `cli/src/celian/resolve.py` ne tire `identity` que sur `local` en profil `standard`. Suite : aucune.
- E21-5. Pas de shell : `catalog-check`, `catalog-check-tests`, `cli-tests` et `golden-render` ne sont pas lancés. Attendu de `catalog-check` pour la cible, d'après `_pending_findings` de `scripts/catalog/catalog_rules.py` : `warning: catalog/identity.yaml: targets/gcp/pending: [pending] 5 open item(s), parcours-reel (OPS), ressources-opentofu (OPS), acces-noeuds-prives (OPS), prix-hors-franchise (FINOPS), fournisseur-connexion (PO): 3 blocking, 2 non-blocking, no blueprint may use this target yet (principle IV)`, et 0 erreur. Suite : DSI lance les quatre contrôles avant le commit.

### Étape 22

- E22-1. T026 rendu dans `docs/securite/renovate-installation.md`, sources lues le 2026-12-03. Verdict : acceptable sous conditions, app hébergée « Renovate » de Mend sur le seul dépôt `Endikk/CELIAN`. L'auto-hébergé reste en repli : sa clé privée, dans un secret du dépôt, serait à portée d'un agent qui fait fusionner un workflow (R-07), et elle donne Issues en écriture, donc le tableau de bord (ADR-016).
- E22-2. R4, section 5, lisait le tableau d'intégration de la page de l'âge minimal comme la liste des gestionnaires où le délai s'applique. Faux : ce tableau dit quels gestionnaires de paquets reçoivent aussi l'âge à la régénération des verrous. Le délai de Renovate vaut pour toute source qui donne une date. Corrigé dans le verdict ; R4 n'est pas modifié.
- E22-3. Le ruleset de `main` accepte un contrôle requis de n'importe quelle source (aucun `integration_id`). Renovate aura Commit statuses et Checks en écriture : une identité Renovate compromise pourrait poser onze statuts verts. Condition P2 du verdict, avant l'installation : `integration_id: 15368` (GitHub Actions) sur chaque contrôle. Suite : [OPS] écrit `.github/rulesets/main.json`, Lucas applique.
- E22-4. Les versions transitives que régénèrent `cli/requirements.lock` (uv, sans intégration) et les `packages.lock.json` de l'API (NuGet absent du tableau) échappent aux 7 jours : « Renovate does not currently manage any transitive dependencies ». Écart au principe VI, avec ou sans Renovate installé. Suite : vérification à la main par celui qui fusionne (condition A4), puis [DEV] fait porter l'âge par le gestionnaire de paquets.
- E22-5. `src/front/package.json.jinja` n'est suivi par aucun gestionnaire : le motif par défaut de npm ne lit pas un nom en `.jinja`. Aucune entorse au délai, mais aucun correctif proposé pour le front du blueprint. Suite : question Q2 au DSI.
- E22-6. La condition 3 de l'ADR-016 (ancien jeton classique révoqué, 403 du jeton des agents sur un ticket) est encore ouverte dans `ROADMAP.md`. Elle bloque T027 (condition P1 du verdict).
- E22-7. L'exception de sécurité de `renovate.json` passe sans délai alors que `blueprint-matrix` n'est pas encore un contrôle requis (T036). Suite : condition A3, la matrice verte se vérifie et s'écrit dans la PR jusqu'à T036.

### Étape 23

### Étape 24
