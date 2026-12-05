---
description: "Tâches de la fonctionnalité 004 : plugin Claude Code, de l'entretien au dépôt validé"
---

# Tasks: plugin Claude Code, de l'entretien au dépôt validé

**Input** : [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md) et ses annexes, [data-model.md](data-model.md), [contracts/cli-plugin.md](contracts/cli-plugin.md), [quickstart.md](quickstart.md). Écrit par le DSI le 2026-12-05.

**Prerequisites** : GATE 4 passée le 2026-12-05 ; phase 5 lancée par Lucas sans présentation du plan.

**Tests** : demandés (principe I). Le test précède le code, dans un commit séparé ; le rouge se prouve en local avec le seul test visé.

**Organisation** : étapes 29 à 38 du plan, rangées dans la phase du récit qu'elles rendent testable. Worktree par étape, une PR en fin de lot, [SECU] relit le lot.

## Format: `[ID] [P?] [Story] Description`

- `Étape :`, `Porteur :`, `Dépend de :`, `Trace :` comme dans la spec 003.

## Règles qui valent pour toutes les tâches

- Aucune commande cloud, aucun push sans confirmation, aucun secret demandé ni gardé (principes IX et X).
- Aucun interpréteur lancé à la main, ni `curl` ni `wget` ; `--no-verify` interdit, seul `SKIP=<hook>`.
- Toute modification du blueprint se committe, puis le golden se rend depuis HEAD et se committe ensemble (`golden-render` lit HEAD, pas l'arbre de travail).
- Chaque étape note ses écarts sous `E<étape>-<n>`.

---

## Phase 1 : Setup

- [ ] T001 Créer un worktree par étape depuis `origin/main` et les consigner dans `CELIAN-a-nettoyer.md` à la fin du lot. Porteur : DSI.

## Phase 2 : Foundational

### Étape 29 : CI du premier push (RS-09)

- [x] T002 Écrire en rouge une partie de matrice qui rejoue la CI d'un rendu : sur `both-standard` et `gcp-only` au moins, `pre-commit run --all-files` du projet rendu, avec les seuls outils que son `.github/workflows/ci.yml` installe ; rouge attendu (Betterleaks absent). Ajouter la partie au verdict `blueprint-matrix` et au test de forme du workflow. Étape : 29. Porteur : [OPS]. Trace : critère du MVP (CI du premier push) ; RS-09, E25-5. Faite le 2026-12-05 : rouge `ef54356` (test local `tests/matrix/test_render_ci.py` et tests de forme), parties `matrix-ci (both-standard)` et `matrix-ci (gcp-only)` en `dcdde3a`, puis celles des trois autres combinaisons (rouge `d9367a5`, parties `81eb6a6`, E29-6) ; écarts E29-1 à E29-8.
- [x] T003 Corriger `blueprints/saas-b2b/.github/workflows/ci.yml` (et sa variante si elle existe) pour installer par `tests/tools/install.sh` chaque outil que les hooks du projet exigent, jusqu'au vert de T002 ; golden régénéré. Dépend de : T002. Étape : 29. Porteur : [OPS]. Trace : RS-09. Faite le 2026-12-05 : vert `afc6753`, golden `d97bc35` ; aucune variante de `ci.yml` dans le blueprint.

---

## Phase 3 : User Story 1, lancer et vérifier les prérequis (P1)

### Étape 30 : `celian doctor` (RS-03)

- [x] T004 [P] [US1] Écrire en rouge les tests de `celian doctor` : un outil absent rend le code 2 avec `missing: <outil>: <lien>` ; tout présent rend 0 ; `plugin/data/prerequisites.yaml` contient la même liste que le README de CELIAN. Étape : 30. Porteur : [DEV]. Trace : FR-002 ; US-001.
- [x] T005 [US1] Écrire `plugin/data/prerequisites.yaml` (outils du parcours complet, lien officiel lu et daté) et `cli/src/celian/doctor.py`, jusqu'au vert de T004 ; mettre le README de CELIAN à jour. Dépend de : T004. Étape : 30. Porteur : [DEV]. Trace : FR-002.

---

## Phase 4 : User Story 2, entretien et spec validée (P1)

### Étape 31 : `questions.yaml` et `celian answers` (RS-04, RS-05)

- [x] T006 [P] [US2] Écrire en rouge les tests de `celian answers` : les réponses par défaut donnent une spec qui passe `celian validate` pour chacune des cinq combinaisons ; au plus douze questions par défaut ; aucune question ne nomme un secret ; une réponse caduque est retirée ; une réponse manquante est reposée ; les règles d'hébergement R0 à R4 donnent mode et raison sur un catalogue de test à deux options ; au MVP, `managed` et « seule option couverte » partout. Étape : 31. Porteur : [DEV]. Trace : FR-003 à FR-007, FR-017 ; US-002, US-003, US-013.
- [x] T007 [P] [US2] Écrire en rouge le test qui compare `plugin/data/out-of-scope.yaml` à la section 6 du PRD (une réponse par demande hors MVP). Étape : 31. Porteur : [DEV]. Trace : FR-008.
- [x] T008 [US2] Écrire `plugin/data/questions.yaml` (les huit questions de R3, D1, et les trois questions d'hébergement conditionnelles), `plugin/data/out-of-scope.yaml` et `cli/src/celian/answers.py` (lecture du compte GitHub par `gh` quand il est connecté, sinon aucun défaut), jusqu'au vert de T006 et T007. Dépend de : T006, T007. Étape : 31. Porteur : [DEV]. Trace : FR-003 à FR-008 ; D31.

---

## Phase 5 : User Story 4, un ADR par choix (P2)

### Étape 32 : ADR du projet et `celian adr-check` (RS-06)

- [ ] T009 [US4] Écrire en rouge les tests de `celian adr-check` et du rendu des ADR : 2, 5 ou 6 ADR selon la combinaison ; en-tête `spec_fields:` ; raison reprise mot pour mot ; faits du catalogue identiques ; un champ sans ADR ou un ADR sans champ rend le code 1. Dépend de : T008. Étape : 32. Porteur : [DEV]. Trace : FR-013 ; US-010, US-014.
- [ ] T010 [US4] Écrire le rendu de la partie factuelle des ADR par la CLI (modèle dans le blueprint, sous `docs/adr/` du projet) et `cli/src/celian/adr.py`, jusqu'au vert de T009 ; dater le catalogue utilisé dans `celian.lock.yaml` (risque de R3). Dépend de : T009. Étape : 32. Porteur : [DEV]. Trace : FR-013.

---

## Phase 6 : User Story 3, générer, valider et corriger (P1)

### Étape 33 : `celian check` (RS-07)

- [x] T011 [US3] Obtenir le verdict de [SECU] sur la liste fermée des commandes que la CLI peut lancer (`pre-commit`, `task`), sans shell ni argument venu de l'entretien, et l'écrire dans RS-07. Étape : 33. Porteur : [SECU]. Trace : RS-07.
- [x] T012 [US3] Écrire en rouge les tests de `celian check` : codes 0 à 3 ; l'arbre de référence enregistré après `generate` ; un fichier modifié hors `docs/adr/` et de la spec rend 3 (`outside_zone`) ; un échec des hooks, du statique, des tests ou du démarrage rend 3 (`blueprint`) ou 2 (environnement) ; seul un ADR en échec rend 1 ; la quatrième correction rend 3 (`limit`) ; sortie `--json` conforme à `data-model.md`. Dépend de : T011, T003. Étape : 33. Porteur : [DEV]. Trace : FR-009 à FR-012 ; D32.
- [x] T013 [US3] Écrire `cli/src/celian/check.py` jusqu'au vert de T012. Dépend de : T012. Étape : 33. Porteur : [DEV]. Trace : FR-009 à FR-012. Faite le 2026-12-05 dans `project_check.py`, `project_tree.py` et `toolrun.py` (E33-6) ; preuves en E33-15.

---

## Phase 7 : User Story 5, livraison (P2)

### Étape 34 : `celian commit` (RS-08)

- [ ] T014 [US5] Écrire en rouge les tests de `celian commit` : refus (code 3) sans `pass` pour l'arbre courant ; premier commit conforme aux Conventional Commits avec les hooks du projet, sans `--no-verify`. Dépend de : T013. Étape : 34. Porteur : [DEV]. Trace : FR-014.
- [ ] T015 [US5] Écrire `cli/src/celian/commit.py` jusqu'au vert de T014. Dépend de : T014. Étape : 34. Porteur : [DEV]. Trace : FR-014.

---

## Phase 8 : le plugin et ses skills

### Étape 35 : `plugin/`, place de marché, `bin/celian` (RS-01, RS-02)

- [ ] T016 Vérifier à la documentation de Claude Code, lue et datée, les champs exacts des skills et le contenu du cache d'installation d'un plugin (points non vérifiés de `research.md`). Étape : 35. Porteur : [DEV]. Trace : RS-01.
- [ ] T017 Écrire en rouge `tests/ci/plugin-shape-test.sh` : manifeste avec `engines` 2.1.324 au moins ; place de marché à la racine avec l'entrée du plugin ; chaque skill a sa description ; aucun hook ni serveur MCP dans le plugin ; `claude plugin validate --strict` si l'outil est présent. Étape : 35. Porteur : [DEV]. Trace : FR-001.
- [ ] T018 Écrire `.claude-plugin/marketplace.json`, `plugin/.claude-plugin/plugin.json`, `plugin/bin/celian` (clone figé sous `${CLAUDE_PLUGIN_DATA}`, environnement depuis le verrou avec empreintes) et les skills `start`, `check`, `deliver`, `update` ; chaque étape affiche sa durée (FR-018) ; le skill `deliver` ne crée le dépôt GitHub et ne pousse qu'après confirmation. T017 au vert. Dépend de : T005, T008, T010, T013, T015, T016, T017. Étape : 35. Porteur : [DEV]. Trace : FR-001, FR-014 à FR-016, FR-018 ; D29, D30.

### Étape 36 : évaluations et mesure

- [ ] T019 Écrire les évaluations des skills par `claude plugin eval` si sa disponibilité se confirme, sinon un essai de bout en bout noté sur les cinq exemples de spec ; relever la durée de chaque étape. Dépend de : T018. Étape : 36. Porteur : [QA]. Trace : SC-001 à SC-007 ; FR-018.

---

## Phase 9 : Polish

- [ ] T020 Relire le lot en une passe : liste fermée des commandes, `bin/celian`, skills, aucun push ni commande cloud sans confirmation. Dépend de : T002 à T019. Étape : 37. Porteur : [SECU].
- [ ] T021 Fusionner le lot, régénérer le golden si le blueprint change, pousser, ouvrir la PR, corriger la CI une fois. Dépend de : T020. Étape : 38. Porteur : DSI.
- [ ] T022 Essai de bout en bout par Lucas sur son poste : installation depuis la place de marché, entretien, génération, `check`, livraison vers un dépôt de test confirmé. Résultat noté ici. Dépend de : T021. Porteur : Lucas. Trace : GATE 5.

## Dependencies & Execution Order

- T002, T003 d'abord, en parallèle de T004 à T008.
- T009, T010 après T008 ; T011 en parallèle ; T012, T013 après T011 et T003 ; T014, T015 après T013.
- T016, T017 en parallèle dès le départ ; T018 après les commandes ; T019 après T018.

## Écarts relevés

### Étape 29

- E29-1. Inventaire des hooks du `.pre-commit-config.yaml` rendu, le même sur les cinq combinaisons à l'exclusion `local/vendor` près. Un seul hook dépend d'un outil absent du runner : `betterleaks` (`repo: local`, `language: system`), dont le script `tests/tools/betterleaks-hook.sh` s'arrête sans `betterleaks` sur le PATH ; il appelle aussi `bash`, `awk`, `head`, `tr` et `printenv`, présents sur `ubuntu-latest`. `no-em-dash` est en `pygrep` : rien à installer. Les hooks distants reçoivent leur environnement de pre-commit : `pre-commit-hooks` et `shellcheck-py` en python ; `markdownlint-cli2`, `commitlint` et `renovate-config-validator` en node (node du runner, sinon téléchargé) ; `actionlint` en golang (go du runner, sinon amorcé). Langages lus le 2026-12-05 dans les `.pre-commit-hooks.yaml` aux revs du rendu, dans le cache pre-commit du poste. Comportement de pre-commit lu le 2026-12-05 sur <https://pre-commit.com/> (sections `unsupported`, `node`, `golang`) et dans les sources de pre-commit 4.7.0, la version de `PRE_COMMIT_VERSION` (`clientlib.py`, `all_languages.py`, `languages/node.py`, `languages/golang.py`). actionlint lance shellcheck s'il le trouve sur le PATH : le runner le fournit, à la CI du projet comme au rejeu. `tests/matrix/test_render_ci.py` garde cet inventaire : un nouveau hook sans environnement doit figurer dans `HOOK_TOOLS`, un nouveau dépôt distant dans `REMOTE_LANGUAGES`, sinon le test échoue.
- E29-2. Preuves. Rouge `ef54356` : `PYTEST_ADDOPTS="-k render_ci" PATH="<scratchpad>/bin:$PATH" pre-commit run blueprint-tests --all-files`, 5 échecs (`test_the_ci_installs_every_tool_of_the_hooks_before_running_them` sur les cinq combinaisons : Betterleaks jamais installé) et 10 réussites ; `bash tests/ci/matrix-workflow-test.sh`, 4 échecs ; `bash tests/ci/matrix-verdict-test.sh`, 2 échecs. Parties de matrice `dcdde3a` : les deux tests shell passent. Vert `afc6753` : la même commande, `-k` élargi à `render_calls`, `generated_workflows`, `template_hygiene`, `neutral_text`, `render_links`, `single_target` et `lite_profile`, 204 réussites. Golden `d97bc35`, rendu depuis `afc6753` par `golden-render` : seul `.github/workflows/ci.yml` change ; `-k "golden_equals_render or render_ci"`, 24 réussites. S03, S17, S32, S37 et S38 passent sur le golden.
- E29-3. Ce qui ne se prouvera qu'en CI. Le rouge des parties `matrix-ci` n'existe qu'au commit `dcdde3a`, qui ne sera pas poussé seul : il n'aura jamais tourné. Les trois parties de E29-6 arrivent après le correctif et n'ont jamais été rouges. Le vert reste aussi à voir : premier `pre-commit run --all-files` et premier validateur de Renovate sur un vrai rendu, qui porte `.copier-answers.yml` et `celian.lock.yaml`, que le golden ne garde pas ; premier passage sur un rendu `gcp-only`, X01 ne jouant que le golden. Au rejeu comme au premier push réel, le hook `betterleaks` ne scanne rien, puisque rien n'est indexé après le commit ; le scan de l'historique reste au workflow `secrets` du projet, que la matrice ne rejoue pas.
- E29-4. Les parties `matrix-ci` recopient le job `pre-commit` du `ci.yml` du blueprint (env, étapes, plus un `working-directory` par étape) au lieu de l'interpréter : GitHub exécute lui-même les étapes, `$GITHUB_PATH` compris. Une étape `Commit the render, as the first push of the project` précède la copie, parce que `pre-commit run --all-files` ne voit que les fichiers suivis. `tests/ci/matrix-workflow-test.sh` refuse toute dérive : autre job dans ce `ci.yml`, action autre que checkout, setup-uv et cache, setup-uv différent de celui de l'action composite, env, commentaire Renovate ou étape différents. Six mutations sur une copie en scratchpad l'ont fait échouer chacune. Le commentaire `# renovate: datasource=pypi depName=pre-commit` est recopié pour que la PR de Renovate déplace aussi cette copie ; sinon le test de forme la fait échouer.
- E29-5. L'action composite `render-combination` gagne l'entrée `kind-kubectl`, à `"true"` par défaut : les autres parties ne changent pas. Les parties `matrix-ci` passent `tools: ""` et `kind-kubectl: "false"` : leur PATH ne porte que le runner, uv et ce que le `ci.yml` du rendu installe. Le venv du verrou reste dans `$RUNNER_TEMP/venv`, hors du PATH.
- E29-6. Les cinq combinaisons, sur décision du DSI du 2026-12-05 : le critère du MVP vaut pour tout projet généré, et les runners d'un dépôt public ne coûtent rien. La première livraison couvrait `both-standard` et `gcp-only`, le minimum de T002. S'y ajoutent `matrix-ci (local-lite)`, `matrix-ci (local-standard)` et `matrix-ci (both-lite)`, avec les mêmes étapes, dans le verdict et dans son contrat. Rouge `d9367a5` : `bash tests/ci/matrix-workflow-test.sh`, 4 échecs (2 parties au lieu de 5, trois parties absentes) ; `bash tests/ci/matrix-verdict-test.sh`, 3 échecs. Parties `81eb6a6` : les deux tests passent. Le test de forme exige désormais une partie par combinaison de `tests/matrix/test_matrix_combinations.py`.
- E29-7. `language: system` est un alias : pre-commit 4.4.0 l'a renommé `unsupported`, et sa documentation annonce le retrait de l'alias dans une version future (<https://pre-commit.com/>, lu le 2026-12-05). Le test accepte les deux noms. Le hook du rendu et celui de CELIAN restent en `system`, que S37 exige du rendu. Une version de pre-commit sans l'alias casserait les deux configurations. Suite, [DEV] et [SECU] : passer à `unsupported`, avec S37, avant que Renovate ne propose cette version.
- E29-8. `SKIP=blueprint-tests` sur chaque commit de l'étape, après le test visé (rouge prouvé, puis vert). La suite `blueprint-tests` complète et `run-static.sh` sur les cinq rendus restent à la CI.

### Étape 30

- E30-1 : `doctor` ne lit aucune version. Le test `test_the_only_process_the_code_starts_is_git` (`tests/cli/test_no_cloud_no_secret.py`) refuse tout autre processus que `git`, et je ne l'ai pas élargi : la présence se lit par `shutil.which`, sans processus, et un test le vérifie (aucun outil simulé n'est lancé). Les versions restent contrôlées par le projet rendu (`task up`, `tests/tools/install.sh`, contrôles de `task check`). Lire une version demande le verdict [SECU] de T011 sur la liste fermée.
- E30-2 : le test des commandes de `test_packaging.py` passe de trois à quatre (`doctor`), suivant `contracts/cli-plugin.md`. Le hook `cli-tests` se déclenche aussi sur `plugin/data/` et `README.md`, sinon la comparaison avec le README ne tournerait pas en local quand seul le README change.
- E30-3 : le lien de Betterleaks est la page de la release v1.10.1, pas le README du projet : ce README installe la version 2 (Homebrew, `go install` du module v2), que le hook du projet refuse (ADR-017). Le lien suit `BETTERLEAKS_VERSION` de `tests/tools/install.sh` à la main ; aucun test ne les lie, une PR de Renovate qui monte la version doit le changer.
- E30-4 : `doctor` contrôle les quatorze outils avant l'entretien, donc avant de connaître les cibles. Un projet GCP seul se voit demander `kind` et `openssl`, qui ne servent qu'à `task up`. FR-002 place le contrôle avant toute question ; une option `--targets`, ou un second passage après la question des cibles, est à trancher par [PO].
- E30-5 : risque pour T012. Le contrôle S09 de `task check` exige un `kubectl` qui embarque Kustomize v5.8.1 et un `kustomize` 5.4.2 exactement, et son message renvoie à `scripts/ci/install-kind-kubectl.sh`, un script de CELIAN que le projet rendu ne porte pas. Sur le poste d'un utilisateur, `task check` peut échouer en S09 alors que `doctor` passe. À voir par [OPS].
- E30-6 : hors de la liste, `gh`, Claude Code et Python. Le push ne demande que Git et les identifiants du tech lead (FR-014, FR-015) ; si le skill `deliver` (T018) crée le dépôt par `gh`, `gh` entre dans la liste à ce moment. Claude Code fait tourner le plugin, et `bin/celian` vérifie Python lui-même (RS-02 ; R2, Q2, point 2).
- E30-7 : à la relecture, le lien d'installation est restreint à l'ASCII imprimable sans espace. Il s'affiche dans la ligne `missing:`, et une liste passée par `--prerequisites` pourrait sinon écrire une séquence de contrôle dans le terminal. Test rouge et correctif dans deux commits.

### Étape 31

- **E31-1.** La CLI ne lance que `git`, et `test_the_only_process_the_code_starts_is_git` le tient : lancer `gh api user` l'aurait cassé. Le compte GitHub arrive donc par `--github-account`, que le skill remplit après `gh api user --jq .login` lancé par l'outil Bash. Le verdict [SECU] du 2026-12-05 sur T011 (commit b860088, autre branche) le confirme : la CLI ne lance jamais `gh`, et la règle « git seul » reste jusqu'à la liste fermée de l'étape 33. Sans compte, ni le dépôt ni les propriétaires n'ont de défaut (décision du DSI). D31 et T008 (« lecture du compte par `gh` ») se lisent « lu par le skill ».
- **E31-2.** Contrat élargi : `celian answers` prend aussi `--set ID=VALUE`, `--pending`, `--github-account` et `--questions`. Sans `--set` ni `--pending`, le modèle écrirait lui-même le YAML des réponses, et ni le retrait des réponses caduques ni le suivi des défauts dérivés (FR-007) ne seraient déterministes (FR-005). Une réponse manquante à `--out` rend le code 1, avec `missing: <id>`. `contracts/cli-plugin.md` mis à jour.
- **E31-3.** Identifiants des questions en minuscules et tirets, comme le veut `data-model.md`, et non avec les tirets bas de R3 (`project-name`, `hosting-operations`). Choix de `targets` : `local-and-gcp`, `local`, `gcp`.
- **E31-4.** `stateful` de `gateway` (false) et de `secrets` (true) ajoutés : R3 ne le fixe que pour `database` et `cache`. Sans effet au MVP, une seule option par brique ; à relire par [ARCHI].
- **E31-5.** Effet de `repository` : R3 annonce le marqueur `OWNER/REPO` dans le README quand le dépôt reste vide hors GCP. Ce marqueur n'existe plus dans `blueprints/saas-b2b/`, où le dépôt ne sert qu'à la couche `gcp/` ; l'effet dit seulement que la réponse peut rester vide hors GCP. Effet de la région : « les secrets » retirés du texte, pour que le test sans secret porte aussi sur les effets.
- **E31-6.** Provenance des réponses (R3, 1.2) sans champ propre : une réponse égale au défaut qu'elle avait avant le changement suit sa source, une autre ne bouge jamais. Une valeur tapée identique au défaut compte comme un défaut accepté. Le fichier de réponses garde les trois champs de `data-model.md`.
- **E31-7.** Le catalogue de test à deux options est la mutation `two-covered-options` de `tests/cli/celian_catalog_testing.py` : une copie du vrai catalogue écrite dans le dossier temporaire du test, jamais dans `catalog/`. Les douze combinaisons de réponses se testent en plus sur des catalogues typés.
- **E31-8.** Le hook `cli-tests` lit aussi `plugin/data/` et `docs/prd-mvp.md` (filtre `files:`), sinon un changement des questions ou du PRD ne relance pas les tests en local. Deux tests existants ajustés : `test_packaging.py` (liste des commandes) et `test_no_cloud_no_secret.py` (`answers.py` écrit le fichier de réponses et la spec). Conflit attendu avec l'étape 30 (`doctor`) sur `COMMANDS` et sur ce test de la liste.
- **E31-9.** Un test du commit rouge corrigé au vert : celui de la spec refusée laissait le dépôt vide, donc les propriétaires sans défaut ; il les tape désormais. Le code n'a pas changé pour ce test.
- **E31-10.** `out-of-scope.yaml` couvre les dix lignes de la section 6 du PRD, plus six réponses : montage hybride, option non couverte, secret, apply, licence et langue (décisions de Lucas du 2026-12-05). La ligne « Créer le dépôt GitHub » de R3 est écartée : la spec 004 l'inclut depuis l'alignement sur Q3. Le plafond de budget n'y figure pas, il se règle au moment de l'apply (R-05). Q4 du PRD (langue posée à l'entretien) reste à aligner par [PO] (O3 de R3).

### Étape 32

### Étape 33

- E33-1. Verdict [SECU] de T011 (RS-07, point 3) : `celian answers` ne lance pas `gh` ; le skill lit le compte par `gh api user --jq .login` et le passe comme valeur par défaut. T008, D31, RS-04 et `data-model.md` placent cette lecture dans `answers.py` : à aligner par le DSI.
- E33-2. `celian doctor` ne lance aucun processus au MVP, sans lecture de version (RS-07, point 1) ; R2 (Q2) la laissait ouverte.
- E33-3. `celian commit` lance `pre-commit install --overwrite` (entrée `hooks-install`), que R2 (Q6) laissait au plugin : sans lui, `git commit` tournerait sans les hooks du projet.
- E33-4. `-x` existe dans Task 3.54.0. Le binaire 3.54.0 qu'installe `tests/tools/install.sh` (somme vérifiée) affiche dans `task --help` : `-x, --exit-code  Pass-through the exit code of the task command.` Même définition dans les sources au tag v3.54.0 (`internal/flags/flags.go`, vers la ligne 153, <https://raw.githubusercontent.com/go-task/task/v3.54.0/internal/flags/flags.go>), lues le 2026-12-05. La table garde `-x`.
- E33-5. Clés posées par `git init`. Sur le poste (Git 2.54.0, Apple Git-157, `HOME` vide, `GIT_CONFIG_NOSYSTEM=1`) : `core.repositoryformatversion`, `core.filemode`, `core.bare`, `core.logallrefupdates`, `core.ignorecase`, `core.precomposeunicode`. Les sources de Git 2.54.0 (`setup.c` et `compat/precompose_utf8.c`, <https://raw.githubusercontent.com/git/git/v2.54.0/setup.c>, lues le 2026-12-05) écrivent aussi, selon le poste, `core.symlinks` (système de fichiers sans liens symboliques), `extensions.objectformat` et `extensions.refstorage` (réglages `init.default*` du poste) ; et, sur des options que `generate` ne passe pas, `core.worktree`, `core.sharedrepository`, `receive.denyNonFastforwards`, `extensions.submodulepathconfig`. La liste blanche ajoute les trois premières à celle du verdict : elles ne lancent rien. `test_the_keys_git_init_writes_are_all_allowed` rejoue un vrai `git init`, sous macOS ici et sous Linux en CI. `git config --local --list -z` lit le seul `.git/config` sans suivre les `include` (<https://git-scm.com/docs/git-config>, Git 2.56.1, lue le 2026-12-05) : un `include.path` est refusé comme clé. À relire par [SECU] (T020).
- E33-6. Noms des modules. `cli/src/celian/check.py` existe déjà : `check_spec`, que partagent `validate`, `generate`, `update` et `answers`, et sans doute `adr.py` de l'étape 32. Le renommer casserait la fusion du lot. La commande vit dans `project_check.py` (passage, compteur, rapport), avec `project_tree.py` (arbre du rendu, zone, contrôles de `.git/`) et `toolrun.py` (table et lanceur).
- E33-7. Ordre des vérifications. L'entrée `hooks-agent` passe avant `hooks` quand l'agent a écrit des ADR : sans elle, une faute de Markdown dans un ADR ferait échouer `hooks` sur tout le dépôt, donc un code 3 `blueprint`, contre FR-010. Son échec rend 1 et saute les vérifications du blueprint ; `adr-check` tourne quand même. `adr-check` reste en dernier, comme le demande le DSI : un ADR mal relié ne se voit qu'après `task up`, jusqu'à 16 minutes plus tard (R2, Q3). L'avancer avant `hooks` est à trancher par le DSI (tranché : E33-16). Un échec arrête les suivantes : pas de `task up` sur un blueprint en défaut.
- E33-8. Rapport et état, reportés dans `data-model.md`. Chaque vérification porte `executable` (chemin résolu, verdict, point 2f) et `log`. `reason` prend aussi les raisons du code 2 : `timeout` (verdict, point 2e), `missing_tool`, `tool_in_project`, `preflight`, `busy` et les autres. `.git/celian/` gagne `checks-left.json` et `lock`. Un nouveau passage sur le même arbre garde son numéro (R2, Q5 : une tentative suit une modification) : un code 2 réglé par le tech lead ne coûte pas de correction. La limite ne lance rien et n'écrit rien ; `last-check.json` n'est écrit que par un passage qui a lancé les vérifications.
- E33-9. `update.py` importe `shlex` (spec 003, T018) pour citer un chemin dans la commande `git restore` qu'il affiche. Le verdict l'interdit partout. Le test garde l'interdiction avec une exception : `update.py`, en `import shlex`, pour `shlex.quote` seul. À relire par [SECU] (T020).
- E33-10. Refus du préalable de `task up`. `preflight.sh` sort en 1, comme un défaut (en-tête du script). Le code 2 se reconnaît à l'absence de la ligne `Step preflight:`, que `local/scripts/steps.sh` imprime quand l'étape passe. C'est un couplage au format de `steps.sh` : un code de sortie propre au préalable serait plus sûr, à voir par [OPS]. Un échec de S14 quand le registre d'OpenTofu ne répond pas reste en `blueprint` (R2, Q5).
- E33-11. `gitrun.py` prend aussi le `PATH` nettoyé et un délai de 300 s. Sans le nettoyage, une entrée vide ou `.` du `PATH` ferait lancer un `git` écrit dans le projet dès le premier appel à Git, avant tout contrôle. `test_a_tool_planted_in_the_project_never_runs` le prouve.
- E33-12. `generate` indexe tout le rendu dans l'index du dépôt, et non dans un index temporaire comme le proposait R2 (Q4) : `pre-commit run --all-files` ne voit que les fichiers indexés (E29-4), et `check` indexe aussi avant les hooks. Un faux `pre-commit` relève `git ls-files` : l'index n'est pas vide quand les hooks tournent.
- E33-13. L'entrée `commit` est dans la table dès maintenant, puisque le test l'égale à celle du verdict. `SSH_AUTH_SOCK` et `GPG_AGENT_INFO` (décision du DSI, RS-07, point 5) arrivent à l'étape 34 : le test des variables refuse la lecture d'un nom qui contient `auth`, et devra s'amender dans la même PR.
- E33-14. Non prouvé, et risques. Le vrai pre-commit sur un rendu juste après `generate` (verdict, point 4) n'a pas tourné, sur consigne du DSI ; les faux outils le remplacent. La liste des sorties des vérifications (`.task/`) vient de la lecture des scripts, pas d'une mesure : S14, S15 et S40 travaillent hors de l'arbre, et rien dans `local/scripts/` n'écrit dans le projet. Un premier vrai passage (T019, T022) peut en révéler d'autres, qui partiraient en `blueprint`. Un `.DS_Store` posé par le Finder compte hors zone (code 3 ; levé par E33-17). Le compteur vit dans `.git/celian/` : un agent qui a le shell peut l'effacer, il ne protège pas plus que la consigne du skill. `celian update` ne réécrit pas `base-tree` : `check` sur un projet mis à jour rend `outside_zone`, hors du parcours de livraison (levé par E33-18).
- E33-15. Preuves. Rouge `25bda76` : `PYTEST_ADDOPTS="-k 'check or only_process or toolrun'" PATH="<scratchpad>/bin:$PATH" pre-commit run cli-tests --all-files`, 2 erreurs de collecte (`project_check` et `toolrun` absents), 996 désélectionnés ; avec `--continue-on-collection-errors`, 4 échecs (les deux tests `only_process`, la liste des commandes, les étapes de `generate`). Trois tests corrigés en `6953730`, sans rien changer à ce qu'ils exigent : `import os` manquant, sortie portée à 18 000 lignes pour dépasser 1 Mio, délai du test de délai porté à 3 s (le faux `task` doit poser son piège avant le SIGTERM sur un poste chargé), exception E33-9. Vert `542692c` : la même commande, 98 réussites ; `cli-tests` complet vert en 336 s, et de nouveau dans le hook du commit ; `blueprint-tests` limité à `golden_equals_render or renders_without_error or holds_the_folder`, 19 réussites ; le reste de cette suite, dont `run-static.sh` sur chaque rendu, reste à la CI. Betterleaks a refusé une URL de proxy factice écrite en clair dans un test : elle se compose depuis une constante. `SKIP=cli-tests,blueprint-tests` sur les deux commits de tests, rouges par construction.
- E33-16. Décision du DSI du 2026-12-05 sur E33-7 : `adr-check` passe en premier, après les contrôles de `.git/`, de la zone, de la limite et des outils, avant `hooks-agent`. Son échec (code 1) saute `hooks`, `static`, `test` et `up` ; `hooks-agent` tourne quand même, en quelques secondes, pour que l'agent corrige tout en un passage. Un autre code que 0 ou 1 rend 2 (`adr_check`) sans lancer d'outil. Absente de la CLI, l'entrée reste `absent` et ne bloque pas.
- E33-17. Décision du DSI du 2026-12-05 : `.DS_Store` et `Thumbs.db`, à toute profondeur et sous ces noms exacts, ne comptent ni comme changement ni comme fichier ignoré neuf, au contrôle de la zone comme après une vérification. Ils n'entrent pas non plus dans l'index : `git add -A` reçoit `:(exclude,glob)**/.DS_Store` et `:(exclude,glob)**/Thumbs.db`, pour que `celian commit` ne les committe pas. Selon le glossaire de Git (entrée « pathspec », <https://git-scm.com/docs/gitglossary>, Git 2.56, lu le 2026-12-05), `**/foo` vise « file or directory "foo" anywhere » : un fichier rangé sous un dossier nommé `Thumbs.db` serait écarté de l'index sans être du bruit. Il apparaît alors comme non suivi et compte hors zone ; un test le prouve. Tout autre fichier ignoré compte toujours (verdict [SECU]).
- E33-18. Décision du DSI du 2026-12-05 : sur son code 0 seulement, `celian update` réécrit `base-tree` et met `attempts` à 0. Le code 0 couvre aussi « already at », qui n'écrit rien d'autre. Il vide aussi `checks-left.json`, dont l'arbre se rapportait à l'ancienne référence. L'arbre se calcule par un index à part (`.git/celian/index`, retiré ensuite) : l'index de l'équipe ne bouge pas, et le test du fichier temporaire du verrou (aucun `??` après la mise à jour) garde son sens. `gitrun.py` passe donc `GIT_INDEX_FILE` quand l'appelant nomme un index, et aucune autre variable `GIT_*` : à relire par [SECU] (T020). Sur les codes 1, 2 et 3, `.git/celian/` reste octet pour octet (test). Un échec de cette écriture rend 2 et dit que la mise à jour est écrite.
- Preuves de E33-16 à E33-18. Rouge `0142db2` : la même commande qu'en E33-15, 15 échecs et 102 réussites, chacun sur le comportement visé. `826f527` corrige un test qui lisait `checks[0]` comme l'entrée `hooks`. Vert `5176d7d` : la même commande, 117 réussites ; `cli-tests` complet vert dans le hook du commit ; les 19 tests de `blueprint-tests` qui passent par `generate` passent.

### Étape 34

### Étape 35

### Étape 36

### Étape 37
