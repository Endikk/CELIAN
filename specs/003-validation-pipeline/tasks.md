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

- [ ] T004 [P] Écrire en rouge `tests/ci/matrix-workflow-test.sh`, sans réseau, sur le modèle de `tests/ci/e2e-split-test.sh` : `.github/workflows/blueprint-matrix.yml` existe, tourne sur `pull_request` et `push` de `main` sans `paths:` ; il a un job `changes` et cinq jobs explicites nommés `matrix-static (local-lite)`, `matrix-static (local-standard)`, `matrix-static (both-lite)`, `matrix-static (both-standard)`, `matrix-static (gcp-only)`, sans `strategy.matrix` ; chaque partie appelle l'action composite `.github/actions/render-combination` ; chaque action tierce est figée par SHA ; `ci.yml` n'a plus de job `blueprint-matrix`. Brancher le script dans le hook ou le job qui lance déjà `e2e-split-test.sh`. Étape : 19. Porteur : [OPS]. Trace : FR-001, FR-006 ; D24, RS-04.
- [ ] T005 Créer `.github/actions/render-combination/action.yml` (installation du verrou par uv, outils de `golden/saas-b2b/tests/tools/install.sh`, kind et kubectl de `scripts/ci/install-kind-kubectl.sh`, `celian generate` de l'exemple donné) en reprenant les étapes du job `blueprint-matrix` de `.github/workflows/ci.yml:175-206` ; créer `.github/workflows/blueprint-matrix.yml` avec `changes` (même règle que `scripts/ci/changed-code.sh` : seule une PR de documentation saute les parties) et les cinq parties statiques, `permissions: contents: read`, `persist-credentials: false` ; retirer la matrice de `ci.yml`. T004 au vert. Dépend de : T004. Étape : 19. Porteur : [OPS]. Trace : FR-001 ; D24.

**Checkpoint** : un rendu `lite` reste en `lite`, et les cinq parties statiques tournent dans leur workflow.

---

## Phase 3 : User Story 1, prouver que chaque combinaison démarre (P1)

**Goal** : `local-lite`, `local-standard` et `both-lite` démarrent sur kind ; les couches `gcp` de `both-lite` et `gcp-only` sont prouvées identiques à celle du golden.

**Independent Test** : casser un fichier que seul `local-lite` contient ; seule la partie `local-lite` échoue (SC-003, T033).

### Étape 18 : identité des couches `gcp` (D25)

- PR : `test(blueprint): prove the gcp layer of both-lite and gcp-only equals the golden one`

- [ ] T006 [P] [US1] Lire sur docs.github.com le statut que rend un job sauté par `if:` pour un contrôle exigé par un ruleset, et l'écrire avec l'URL et la date dans RS-03 de `specs/003-validation-pipeline/research.md`, avec la conclusion : `gcp-on-kind` peut-il entrer au ruleset sans bloquer une PR de documentation ? Étape : 18. Porteur : [QA]. Trace : FR-003 ; RS-03.
- [ ] T007 [P] [US1] Ajouter `both-lite` et `gcp-only` aux `CASES` de `tests/blueprint/test_layer_gcp.py` (lignes 52-55 au 2026-12-03) et étendre `tests/blueprint/test_layer_common.py` à `k8s/`. Si le test passe d'emblée, prouver qu'il échoue sur une différence injectée dans un fichier de la couche `gcp` d'un seul rendu, et le noter en E18. Étape : 18. Porteur : [QA]. Trace : FR-003, FR-004 ; D25, H3.
- [ ] T008 [US1] Corriger dans le blueprint toute différence que T007 trouve hors des valeurs de la spec, ou noter en E18 qu'il n'y en a aucune. Dépend de : T007. Étape : 18. Porteur : [QA], avec [DEV] si le blueprint change. Trace : FR-003, FR-004.

### Étape 19, partie B : démarrage court (RS-01)

- [ ] T009 [US1] Écrire en rouge `tests/ci/boot-render-test.sh`, sans cluster, avec de faux `task`, `kubectl` et client HTTP placés en tête du `PATH` : `scripts/ci/boot-render.sh <rendu> <combinaison>` refuse un dossier qui n'est pas un rendu ; lance `task up` sans `PROFILE` ; en cas d'échec, nomme la combinaison, l'étape (`up`, `pods`, `healthz`) et le pod ou la route ; appelle `task down` dans tous les cas. Étape : 19. Porteur : [OPS]. Trace : FR-002, FR-015 ; RS-01.
- [ ] T010 [US1] Écrire `scripts/ci/boot-render.sh` jusqu'au vert de T009 : garde et HOME jetable repris de `local/tests/e2e/run.sh` du golden, `task up`, attente des pods prêts, 200 sur `/api/healthz` à travers la passerelle (port de `local/tasks/local.yml`), liste des pods non prêts en cas d'échec, `task down` par `trap`. Dépend de : T009. Étape : 19. Porteur : [OPS]. Trace : FR-002, FR-015.
- [ ] T011 [US1] Ajouter à `.github/workflows/blueprint-matrix.yml` les jobs `matrix-boot (local-lite)`, `matrix-boot (local-standard)` et `matrix-boot (both-lite)` : action `render-combination`, Task de `tests/tools/install.sh`, `scripts/ci/boot-render.sh`, délai par job ; étendre `tests/ci/matrix-workflow-test.sh` à leurs noms (rouge d'abord). Dépend de : T005, T010, T003 en fusion de fin de lot. Étape : 19. Porteur : [OPS]. Trace : FR-002 ; D24.

**Checkpoint** : US1 testable seule : les trois démarrages et les deux preuves d'identité tournent.

---

## Phase 4 : User Story 2, un seul verdict exigé sur `main` (P1)

**Goal** : le job `blueprint-matrix` rend le verdict de toutes les parties et le ruleset l'exige.

**Independent Test** : `bash tests/ci/matrix-verdict-test.sh` couvre chaque ligne de [contracts/matrix-verdict.md](contracts/matrix-verdict.md).

### Étape 19, partie C : verdict et ruleset (D24)

- [ ] T012 [US2] Écrire en rouge `tests/ci/matrix-verdict-test.sh` : chaque ligne du tableau de `contracts/matrix-verdict.md` (toutes vertes ; une partie `failure`, `cancelled` ou absente ; parties sautées sur une PR de documentation ; parties sautées sans raison ; `changes` en échec) ; forme du workflow (job `blueprint-matrix`, `if: always()`, `needs:` sur chaque partie et `changes`, aucune partie de ce nom) ; `.github/rulesets/main.json` exige `blueprint-matrix`. Mettre à jour `tests/ci/e2e-split-test.sh` pour qu'il attende des messages nommés par le contrôle (`e2e-lite` ou `e2e-standard`). Étape : 19. Porteur : [QA]. Trace : FR-006, FR-015 ; D24.
- [ ] T013 [US2] Écrire `scripts/ci/matrix-verdict.sh` ; donner à `scripts/ci/e2e-verdict.sh` le nom du contrôle en argument et mettre à jour ses appels dans `.github/workflows/golden-saas-b2b.yml` ; ajouter le job de verdict `blueprint-matrix` au workflow. T012 au vert. Dépend de : T012, T011. Étape : 19. Porteur : [OPS]. Trace : FR-006, FR-015.
- [ ] T014 [US2] Ajouter `{"context": "blueprint-matrix"}` à `.github/rulesets/main.json`, et `{"context": "gcp-on-kind"}` si T006 conclut qu'il ne bloque pas une PR de documentation ; sinon, noter en E19 ce qu'il faut d'abord. Bloquée jusqu'à : T006. Dépend de : T013. Étape : 19. Porteur : [OPS]. Trace : FR-003, FR-007.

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
- [ ] T019 [US3] Écrire le complément du 2026-12-03 de `docs/adr/ADR-002-moteur-templates.md` : forme de `_src_path` et de `_commit`, contexte Git, code 3 qui étend D9, `_skip_if_exists` et `src/front/package.json` (R-11). Dépend de : T018. Étape : 17. Porteur : [ARCHI]. Trace : FR-008 à FR-011 ; D26.

### Étape 19, partie D : épreuve de mise à jour (RS-06)

- [ ] T020 [US3] Écrire `scripts/ci/update-trial.sh`, volets synthétique et réel de RS-06 : clone en `fetch-depth: 0` ; synthétique, N le commit testé, N+1 un commit local qui réécrit la ligne 1 de `blueprints/saas-b2b/Taskfile.yml.jinja`, projet généré en N et commité, mêmes ligne de `Taskfile.yml` et `README.md` modifiées, `celian update` attendu à 3 avec `conflict: Taskfile.yml`, `README.md` conservé, résolution scriptée, puis `tests/run-static.sh` vert ; réel, de `HEAD^1` à `HEAD`, attendu à 0. Ajouter le job `matrix-update` au workflow et à `tests/ci/matrix-workflow-test.sh` (rouge d'abord). Noter en E19 ce que donne `HEAD^1` sur `pull_request`. Dépend de : T018, T005. Étape : 19. Porteur : [OPS]. Trace : FR-010, SC-004 ; RS-06.

**Checkpoint** : la mise à jour se rejoue à chaque PR, conflit compris.

---

## Phase 6 : User Story 4, un projet sans renvoi mort ni appel absent (P2)

**Goal** : aucun lien relatif mort, aucun appel absent, aucune variable jamais affectée dans les cinq rendus.

**Independent Test** : `test_render_links` et `test_render_calls` verts sur les cinq rendus.

### Étape 16 : liens et appels (D27, D28)

- PR : `fix(blueprint): no dead link and no missing call in any render`

- [ ] T021 [P] [US4] Écrire en rouge `tests/matrix/test_render_links.py`, sur les cinq rendus : tout lien Markdown relatif mène à un fichier du rendu, et son ancre existe ; tout renvoi en forme de chemin vers un document de CELIAN est un lien absolu vers `https://github.com/Endikk/CELIAN` à un SHA de 40 caractères. Rouge attendu sur les rendus avec `gcp` : 6 liens morts dans le golden (R3, 2.1). Étape : 16. Porteur : [DEV]. Trace : FR-013 ; D27, RS-07.
- [ ] T022 [P] [US4] Écrire en rouge `tests/matrix/test_render_calls.py`, sur les cinq rendus : tout appel de script en position de commande (`bash <chemin>`, `source`, `.`) mène à un fichier présent ; chaque script de `tests/scan/` a un appelant. Rouge attendu en `lite` (appels de scripts `standard`, corrigés par l'étape 15) et en `gcp-only` (`e27-pulled-images.sh` sans appelant). Étape : 16. Porteur : [DEV]. Trace : FR-012 ; D28, RS-08.
- [ ] T023 [US4] Ajouter à la partie statique un contrôle shellcheck des scripts du rendu qui échoue sur `SC2154`, d'abord en rouge sur le rendu `gcp-only` (`scan-images.sh`, trois variables jamais affectées, R3, 3.4). Le contrôle vit dans `tests/run-static.sh` du blueprint ou dans l'action `render-combination` : choix noté en E16. Étape : 16. Porteur : [DEV]. Trace : FR-012 ; D28.
- [ ] T024 [US4] Corriger les liens : les neuf renvois en forme de chemin de `blueprints/saas-b2b/docs/blueprint.md` deviennent des liens absolus vers le dépôt public à un SHA constant posé une fois ; l'ancre de `gcp/README.md:130` du rendu est corrigée à sa source dans le blueprint. T021 au vert. Dépend de : T021. Étape : 16. Porteur : [DEV]. Trace : FR-013 ; D27.
- [ ] T025 [US4] Corriger E14-11 : `tests/scan/scan-images.sh`, `tests/scan/e27-pulled-images.sh`, `image-classes.sh` et `tests/static/fakes/` deviennent conditionnels à `local` ; S26 sort leurs chemins de sa boucle de présence (ligne 74 au 2026-12-03) ; le commentaire de `Taskfile.yml.jinja:23-26` passe sous `local` ; `blueprints/saas-b2b-inventory.yaml` reçoit `when_targets: [local]` pour ces fichiers ; l'option `kind` de `tests/tools/install.sh` cesse de lire un fichier absent en `gcp-only`. T022 et T023 au vert, sauf les appels `lite` qui attendent l'étape 15. Dépend de : T022, T023. Étape : 16. Porteur : [DEV]. Trace : FR-012 ; D28.

**Checkpoint** : US4 testable seule, une fois l'étape 15 fusionnée pour les rendus `lite`.

---

## Phase 7 : User Story 5, Renovate sur le blueprint (P3)

**Goal** : une première PR de Renovate sur le blueprint, menée au bout.

**Independent Test** : la PR de Renovate est fusionnée ou refusée avec sa raison, golden régénéré.

- [ ] T026 [P] [US5] Rendre le verdict écrit de RS-09 dans `docs/securite/renovate-installation.md` : relire à la source la politique de confidentialité de Mend et le périmètre de `minimumReleaseAge` sur docs.renovatebot.com, datés ; comparer l'app hébergée et Renovate auto-hébergé avec une GitHub App créée par le propriétaire (jamais un PAT classique) ; recommander une option, installation sur ce seul dépôt, conditions. Étape : 22. Porteur : [SECU]. Trace : FR-014 ; RS-09 ; ADR-016.
- [ ] T027 [US5] Choisir l'option et installer Renovate sur le seul dépôt CELIAN. Bloquée jusqu'à : T026 et la décision de Lucas. Porteur : Lucas. Trace : FR-014.
- [ ] T028 [US5] Suivre la première PR de Renovate sur un fichier du blueprint : régénérer le golden dans cette PR (D15), CI verte, fusion ou refus avec sa raison noté en E22 ; ne jamais cocher le tableau de bord. Bloquée jusqu'à : T027. Porteur : DSI. Trace : SC-008 ; D15, ADR-016.

---

## Phase 8 : Polish et sujets transverses

- [ ] T029 [P] Rechercher, en lecture seule, un contournement sourcé au secret `cache-auth` sans version tant que le provider `google` n'a pas `google_memorystore_auth_token` (E5a-33) ; écrire `specs/003-validation-pipeline/research/r5-jeton-cache-gke.md`, daté, avec les options et ce qu'elles coûtent ; aucun `gcloud`, aucun `tofu`. Étape : 20. Porteur : [OPS]. Trace : RS-10 ; décision de Lucas du 2026-12-03.
- [ ] T030 [P] Passer en `blocking: true` les trois champs ouverts d'`identity` sur `gcp` (`parcours-reel`, `ressources-opentofu`, `acces-noeuds-prives`) dans `catalog/identity.yaml`, avec leur `blocking_reason` ; noter dans `docs/adr/ADR-022-catalogue-version-2.md` cette décision et celle sur E5a-13 (le chart `valkey` reste `foundation`) ; `catalog-check` 0 erreur ; aucun rendu ne change (`golden-render` sans diff). Étape : 21. Porteur : [ARCHI]. Trace : FR-016 ; E5a-36, E5a-13, décisions de Lucas du 2026-12-03.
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

### Étape 19

### Étape 20

### Étape 21

### Étape 22

### Étape 23

### Étape 24
