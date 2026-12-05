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

- [ ] T002 Écrire en rouge une partie de matrice qui rejoue la CI d'un rendu : sur `both-standard` et `gcp-only` au moins, `pre-commit run --all-files` du projet rendu, avec les seuls outils que son `.github/workflows/ci.yml` installe ; rouge attendu (Betterleaks absent). Ajouter la partie au verdict `blueprint-matrix` et au test de forme du workflow. Étape : 29. Porteur : [OPS]. Trace : critère du MVP (CI du premier push) ; RS-09, E25-5.
- [ ] T003 Corriger `blueprints/saas-b2b/.github/workflows/ci.yml` (et sa variante si elle existe) pour installer par `tests/tools/install.sh` chaque outil que les hooks du projet exigent, jusqu'au vert de T002 ; golden régénéré. Dépend de : T002. Étape : 29. Porteur : [OPS]. Trace : RS-09.

---

## Phase 3 : User Story 1, lancer et vérifier les prérequis (P1)

### Étape 30 : `celian doctor` (RS-03)

- [x] T004 [P] [US1] Écrire en rouge les tests de `celian doctor` : un outil absent rend le code 2 avec `missing: <outil>: <lien>` ; tout présent rend 0 ; `plugin/data/prerequisites.yaml` contient la même liste que le README de CELIAN. Étape : 30. Porteur : [DEV]. Trace : FR-002 ; US-001.
- [x] T005 [US1] Écrire `plugin/data/prerequisites.yaml` (outils du parcours complet, lien officiel lu et daté) et `cli/src/celian/doctor.py`, jusqu'au vert de T004 ; mettre le README de CELIAN à jour. Dépend de : T004. Étape : 30. Porteur : [DEV]. Trace : FR-002.

---

## Phase 4 : User Story 2, entretien et spec validée (P1)

### Étape 31 : `questions.yaml` et `celian answers` (RS-04, RS-05)

- [ ] T006 [P] [US2] Écrire en rouge les tests de `celian answers` : les réponses par défaut donnent une spec qui passe `celian validate` pour chacune des cinq combinaisons ; au plus douze questions par défaut ; aucune question ne nomme un secret ; une réponse caduque est retirée ; une réponse manquante est reposée ; les règles d'hébergement R0 à R4 donnent mode et raison sur un catalogue de test à deux options ; au MVP, `managed` et « seule option couverte » partout. Étape : 31. Porteur : [DEV]. Trace : FR-003 à FR-007, FR-017 ; US-002, US-003, US-013.
- [ ] T007 [P] [US2] Écrire en rouge le test qui compare `plugin/data/out-of-scope.yaml` à la section 6 du PRD (une réponse par demande hors MVP). Étape : 31. Porteur : [DEV]. Trace : FR-008.
- [ ] T008 [US2] Écrire `plugin/data/questions.yaml` (les huit questions de R3, D1, et les trois questions d'hébergement conditionnelles), `plugin/data/out-of-scope.yaml` et `cli/src/celian/answers.py` (lecture du compte GitHub par `gh` quand il est connecté, sinon aucun défaut), jusqu'au vert de T006 et T007. Dépend de : T006, T007. Étape : 31. Porteur : [DEV]. Trace : FR-003 à FR-008 ; D31.

---

## Phase 5 : User Story 4, un ADR par choix (P2)

### Étape 32 : ADR du projet et `celian adr-check` (RS-06)

- [ ] T009 [US4] Écrire en rouge les tests de `celian adr-check` et du rendu des ADR : 2, 5 ou 6 ADR selon la combinaison ; en-tête `spec_fields:` ; raison reprise mot pour mot ; faits du catalogue identiques ; un champ sans ADR ou un ADR sans champ rend le code 1. Dépend de : T008. Étape : 32. Porteur : [DEV]. Trace : FR-013 ; US-010, US-014.
- [ ] T010 [US4] Écrire le rendu de la partie factuelle des ADR par la CLI (modèle dans le blueprint, sous `docs/adr/` du projet) et `cli/src/celian/adr.py`, jusqu'au vert de T009 ; dater le catalogue utilisé dans `celian.lock.yaml` (risque de R3). Dépend de : T009. Étape : 32. Porteur : [DEV]. Trace : FR-013.

---

## Phase 6 : User Story 3, générer, valider et corriger (P1)

### Étape 33 : `celian check` (RS-07)

- [ ] T011 [US3] Obtenir le verdict de [SECU] sur la liste fermée des commandes que la CLI peut lancer (`pre-commit`, `task`), sans shell ni argument venu de l'entretien, et l'écrire dans RS-07. Étape : 33. Porteur : [SECU]. Trace : RS-07.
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

### Étape 30

- E30-1 : `doctor` ne lit aucune version. Le test `test_the_only_process_the_code_starts_is_git` (`tests/cli/test_no_cloud_no_secret.py`) refuse tout autre processus que `git`, et je ne l'ai pas élargi : la présence se lit par `shutil.which`, sans processus, et un test le vérifie (aucun outil simulé n'est lancé). Les versions restent contrôlées par le projet rendu (`task up`, `tests/tools/install.sh`, contrôles de `task check`). Lire une version demande le verdict [SECU] de T011 sur la liste fermée.
- E30-2 : le test des commandes de `test_packaging.py` passe de trois à quatre (`doctor`), suivant `contracts/cli-plugin.md`. Le hook `cli-tests` se déclenche aussi sur `plugin/data/` et `README.md`, sinon la comparaison avec le README ne tournerait pas en local quand seul le README change.
- E30-3 : le lien de Betterleaks est la page de la release v1.10.1, pas le README du projet : ce README installe la version 2 (Homebrew, `go install` du module v2), que le hook du projet refuse (ADR-017). Le lien suit `BETTERLEAKS_VERSION` de `tests/tools/install.sh` à la main ; aucun test ne les lie, une PR de Renovate qui monte la version doit le changer.
- E30-4 : `doctor` contrôle les quatorze outils avant l'entretien, donc avant de connaître les cibles. Un projet GCP seul se voit demander `kind` et `openssl`, qui ne servent qu'à `task up`. FR-002 place le contrôle avant toute question ; une option `--targets`, ou un second passage après la question des cibles, est à trancher par [PO].
- E30-5 : risque pour T012. Le contrôle S09 de `task check` exige un `kubectl` qui embarque Kustomize v5.8.1 et un `kustomize` 5.4.2 exactement, et son message renvoie à `scripts/ci/install-kind-kubectl.sh`, un script de CELIAN que le projet rendu ne porte pas. Sur le poste d'un utilisateur, `task check` peut échouer en S09 alors que `doctor` passe. À voir par [OPS].
- E30-6 : hors de la liste, `gh`, Claude Code et Python. Le push ne demande que Git et les identifiants du tech lead (FR-014, FR-015) ; si le skill `deliver` (T018) crée le dépôt par `gh`, `gh` entre dans la liste à ce moment. Claude Code fait tourner le plugin, et `bin/celian` vérifie Python lui-même (RS-02 ; R2, Q2, point 2).
- E30-7 : à la relecture, le lien d'installation est restreint à l'ASCII imprimable sans espace. Il s'affiche dans la ligne `missing:`, et une liste passée par `--prerequisites` pourrait sinon écrire une séquence de contrôle dans le terminal. Test rouge et correctif dans deux commits.

### Étape 31

### Étape 32

### Étape 33

### Étape 34

### Étape 35

### Étape 36

### Étape 37
