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

- [ ] T004 [P] [US1] Écrire en rouge les tests de `celian doctor` : un outil absent rend le code 2 avec `missing: <outil>: <lien>` ; tout présent rend 0 ; `plugin/data/prerequisites.yaml` contient la même liste que le README de CELIAN. Étape : 30. Porteur : [DEV]. Trace : FR-002 ; US-001.
- [ ] T005 [US1] Écrire `plugin/data/prerequisites.yaml` (outils du parcours complet, lien officiel lu et daté) et `cli/src/celian/doctor.py`, jusqu'au vert de T004 ; mettre le README de CELIAN à jour. Dépend de : T004. Étape : 30. Porteur : [DEV]. Trace : FR-002.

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

### Étape 34

### Étape 35

### Étape 36

### Étape 37
