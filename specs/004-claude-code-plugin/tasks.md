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

- [x] T009 [US4] Écrire en rouge les tests de `celian adr-check` et du rendu des ADR : 2, 5 ou 6 ADR selon la combinaison ; en-tête `spec_fields:` ; raison reprise mot pour mot ; faits du catalogue identiques ; un champ sans ADR ou un ADR sans champ rend le code 1. Dépend de : T008. Étape : 32. Porteur : [DEV]. Trace : FR-013 ; US-010, US-014.
- [x] T010 [US4] Écrire le rendu de la partie factuelle des ADR par la CLI (modèle dans le blueprint, sous `docs/adr/` du projet) et `cli/src/celian/adr.py`, jusqu'au vert de T009 ; dater le catalogue utilisé dans `celian.lock.yaml` (risque de R3). Dépend de : T009. Étape : 32. Porteur : [DEV]. Trace : FR-013. Faite le 2026-12-05 : rouge `a158f16`, vert `aeda321` ; modèle dans la CLI et commande `celian adr-write` (E32-1, E32-2) ; écarts E32-1 à E32-10.

---

## Phase 6 : User Story 3, générer, valider et corriger (P1)

### Étape 33 : `celian check` (RS-07)

- [x] T011 [US3] Obtenir le verdict de [SECU] sur la liste fermée des commandes que la CLI peut lancer (`pre-commit`, `task`), sans shell ni argument venu de l'entretien, et l'écrire dans RS-07. Étape : 33. Porteur : [SECU]. Trace : RS-07.
- [ ] T012 [US3] Écrire en rouge les tests de `celian check` : codes 0 à 3 ; l'arbre de référence enregistré après `generate` ; un fichier modifié hors `docs/adr/` et de la spec rend 3 (`outside_zone`) ; un échec des hooks, du statique, des tests ou du démarrage rend 3 (`blueprint`) ou 2 (environnement) ; seul un ADR en échec rend 1 ; la quatrième correction rend 3 (`limit`) ; sortie `--json` conforme à `data-model.md`. Dépend de : T011, T003. Étape : 33. Porteur : [DEV]. Trace : FR-009 à FR-012 ; D32.
- [ ] T013 [US3] Écrire `cli/src/celian/check.py` jusqu'au vert de T012. Dépend de : T012. Étape : 33. Porteur : [DEV]. Trace : FR-009 à FR-012.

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

- E32-1. Le modèle vit dans la CLI (`cli/src/celian/adr.py` pour le rendu, `adr_text.py` pour les marques et la comparaison, `adr_project.py` pour la lecture du projet et l'écriture), et non dans le blueprint comme le disait T010. Quatre raisons. Les faits viennent du catalogue, que la CLI lit et que le blueprint ne porte pas : un gabarit Copier demanderait de lui passer chaque fait en donnée. Copier posséderait les fichiers, et `copier update` fusionnerait à trois voies le texte de l'agent, alors que R3 (section 3.3) compte sur Copier pour laisser en place un fichier absent du modèle. Le golden, rendu du blueprint (ADR-020), changerait à chaque revérification d'une date du catalogue. Enfin l'ADR des cibles cite mot pour mot l'effet de la question, qui nomme `gcp/` et `local/` : sur un rendu à une seule cible, `test_single_target_no_trace` le refuserait (motif `gcp[/:]`). Le blueprint ne change pas, le golden n'est pas rendu à nouveau.
- E32-2. La partie factuelle s'écrit par une commande de plus, `celian adr-write <dossier>`, après `generate`. `generate` et le golden restent tels quels ; l'arbre de référence de RS-07, enregistré juste après `generate`, ne contient pas les ADR, qui sont donc des « fichiers nouveaux sous `docs/adr/` », la zone de l'agent au mot près ; la commande se relance après un changement de spec ou un `celian update`, réécrit les faits et garde le texte marqué. La CLI passe de cinq à sept commandes (`adr-write`, `adr-check`), contrat et `cli/README.md` mis à jour. Pour T012 : l'arbre de référence s'enregistre après `generate` et avant `adr-write`. Pour T018 : le skill enchaîne `generate`, `adr-write`, l'écriture de l'agent, puis `check`.
- E32-3. Datation du catalogue (risque R2 de R3, ENF-06) : `celian.lock.yaml` gagne `catalog.sha256`, SHA-256 du nom et du SHA-256 de chaque `catalog/*.yaml` dans l'ordre des noms, et `catalog.verified_on`, le `verified_on` le plus récent des options `local` et `gcp` (compagnons exclus, le chargeur typé ne les date pas). Calcul par `hashlib`, sans processus. `generate` et `update` l'écrivent. `adr-write` et `adr-check` refusent, code 2, un catalogue dont l'empreinte diffère de celle du verrou : un ADR cite le catalogue qui a produit le projet. Chaque ADR reprend l'empreinte et la date dans son tableau d'en-tête, et renvoie aux ADR de CELIAN au commit du blueprint. Limites : l'empreinte dit quel catalogue, pas où le relire, et le catalogue lu peut différer de celui de `blueprint_sha` si la CLI tourne depuis un clone modifié ; le clone figé du plugin (RS-02) les rend égaux. Un verrou écrit avant cette étape n'a pas d'empreinte : les deux commandes le refusent, et `celian update` au même commit ne réécrit pas le verrou (« already at ») ; il faut regénérer. Aucun projet de ce type hors des tests.
- E32-4. Ajout au périmètre : `adr-check` exige le texte de l'agent. Une section marquée vide rend `[adr-text]`, code 1. Le scénario 1 de US4 demande le contexte et les conséquences, et rien d'autre ne vérifie que l'agent les a écrits. Juste après `adr-write`, `adr-check` rend donc 1, deux lignes par ADR. Pour T012 : un rendu neuf suivi de `adr-write` rend 1 tant que l'agent n'a pas écrit. À confirmer par le DSI.
- E32-5. Code 2 ajouté à `adr-check`, que le contrat bornait à 0 et 1 : dossier, spec ou verrou absent ou non ordinaire, verrou sans empreinte ou avec une autre, catalogue, schéma ou questions illisibles. Une spec refusée rend 1 avec les lignes de `validate`, parce que la spec est dans la zone de l'agent avec l'accord du tech lead.
- E32-6. Comparaison : tout ce qui est hors des lignes marquées égale le rendu, octet pour octet ; l'écart se localise par section, une ligne par section. Règles : `adr-missing`, `adr-duplicate`, `adr-field`, `adr-name`, `adr-header`, `adr-file`, `adr-markers`, `adr-layout`, `adr-reason`, `adr-decision`, `adr-facts`, `adr-text`. Conséquence : l'agent n'écrit que dans les fichiers du modèle. Un autre `docs/adr/ADR-*.md` sans champ, ou qui reprend un champ couvert, rend 1. Le sous-dossier `docs/adr/blueprint/` de R3 (3.3) reste libre, la recherche ne descend pas.
- E32-7. Écarts au modèle de R3 (3.2). Aucune date de génération : le rendu reste déterministe et la comparaison se fait octet pour octet ; la date affichée est celle du catalogue. Les champs ouverts (`pending`) du catalogue ne sont pas rendus : leurs porteurs sont des rôles de CELIAN, et le README du projet les liste déjà sous une forme neutre (D20). Les textes libres du catalogue (`detail`, `choose_when`, `establishes`) passent par `neutral_reason`. Les ADR des cibles et du profil citent mot pour mot l'effet de la question (`questions.yaml`) ; ceux d'hébergement citent `/hosting/<brique>/reason`. Les réponses aux critères H1 à H3 restent dans le fichier de réponses, hors du projet : l'agent les cite dans le contexte (aucune n'est posée au MVP).
- E32-8. Vérifié hors des tests : les 42 ADR des cinq combinaisons, vides et remplis, passent `markdownlint-cli2` v0.24.2 avec le `.markdownlint-cli2.yaml` du golden, `no-em-dash`, `trailing-whitespace`, `end-of-file-fixer` et `mixed-line-ending`, lancés par pre-commit dans un dépôt jetable du scratchpad ; les ADR y ont été déposés par un test temporaire, non committé. Un fichier piégé y est bien refusé (MD034, MD012). Le point de R3 sur l'en-tête YAML est ainsi mesuré sur la version figée : ni l'en-tête ni les commentaires HTML des marques ne déclenchent de règle.
- E32-9. Code touché hors des nouveaux modules : `catalog.py` (`Option.facts`, `catalog_digest`, `catalog_stamp`), `resolve.py` (`deduced_bricks` public), `strict_yaml.py` (`load_text`), `generate.py` et `update.py` (empreinte dans `lock_text`). Tests existants ajustés dans le commit rouge : `test_packaging.py` (liste des commandes) et `test_no_cloud_no_secret.py` (`adr_project.py` écrit). Un faux positif de ce dernier : il lit `str.replace` comme `Path.replace` ; `adr.py` échappe la barre verticale par `split` et `join`.
- E32-10. Preuves. Rouge `a158f16` : `PYTEST_ADDOPTS="-k 'adr'" PATH="<scratchpad>/bin:$PATH" pre-commit run cli-tests --all-files`, 77 échecs, aucune réussite. Vert `aeda321` : la même commande, 77 réussites. Un premier passage de `cli-tests` en entier a trouvé le faux positif de E32-9 (1 échec, 1096 réussites, 2 sautés) ; après correction, les familles touchées (`-k "adr or no_cloud or packaging or catalog or generate or update"`) donnent 273 réussites, puis la suite entière passe dans le hook du commit. Ce premier essai de commit a été refusé par commitlint (en-tête de 105 caractères) ; le même index a été committé avec `SKIP=cli-tests,blueprint-tests`, et le message corrigé par `--amend` avant tout push. `SKIP=cli-tests,blueprint-tests` aussi sur le commit rouge, `SKIP=blueprint-tests` sur celui-ci : le blueprint ne change pas, et le rendu ne diffère que par `celian.lock.yaml`, hors de la comparaison au golden. La suite `blueprint-tests` reste à la CI.

### Étape 33

- E33-1. Verdict [SECU] de T011 (RS-07, point 3) : `celian answers` ne lance pas `gh` ; le skill lit le compte par `gh api user --jq .login` et le passe comme valeur par défaut. T008, D31, RS-04 et `data-model.md` placent cette lecture dans `answers.py` : à aligner par le DSI.
- E33-2. `celian doctor` ne lance aucun processus au MVP, sans lecture de version (RS-07, point 1) ; R2 (Q2) la laissait ouverte.
- E33-3. `celian commit` lance `pre-commit install --overwrite` (entrée `hooks-install`), que R2 (Q6) laissait au plugin : sans lui, `git commit` tournerait sans les hooks du projet.

### Étape 34

### Étape 35

### Étape 36

### Étape 37
