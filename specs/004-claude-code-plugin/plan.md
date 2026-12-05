# Implementation Plan: plugin Claude Code, de l'entretien au dépôt validé

**Branch**: `docs/spec-004-plugin` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-claude-code-plugin/spec.md`

## Summary

Le plugin `plugin/` de CELIAN donne une commande d'entrée dans Claude Code. Elle
contrôle les prérequis (`celian doctor`), mène l'entretien depuis une liste de
questions versionnée, fait écrire la spec par la CLI (`celian answers`), génère
le dépôt (`celian generate`), fait écrire les ADR par l'agent, puis lance les
vérifications (`celian check`) dans une boucle bornée à trois corrections.
Ensuite viennent le premier commit (`celian commit`), et la création du dépôt
GitHub et le push après confirmation. Tout ce qui doit être déterministe est
dans la CLI et testé. Le modèle mène la conversation et écrit le texte des ADR.
Avant tout, le plan corrige la CI rendue, qui serait rouge au premier push
(RS-09).

## Technical Context

**Language/Version** : CLI Python inchangée (verrou `cli/requirements.lock`) ;
skills en Markdown de Claude Code ; script `bin/celian` en bash, compatible avec
le bash 3.2 de macOS.

**Primary Dependencies** : Claude Code 2.1.324 au moins (`engines`, R1,
section 5) ; Copier, déjà figé ; les outils du projet généré (`task`,
`pre-commit`, `tofu`, conftest, kind), déjà installés par
`tests/tools/install.sh` du rendu.

**Storage** : fichiers. Réponses de l'entretien dans le dossier de travail,
compteur de tentatives et arbre de référence dans `.git/celian/` du projet.

**Testing** : pytest par les hooks `cli-tests` et `blueprint-tests` ; tests bash
de `tests/ci/` ; `claude plugin eval` pour les skills, si sa disponibilité se
confirme (R1, section 7) ; une partie de matrice qui rejoue la CI d'un rendu.

**Target Platform** : poste macOS ou Linux du tech lead ; runners
`ubuntu-latest` pour la CI.

**Project Type** : plugin Claude Code et CLI dans le dépôt du générateur.

**Performance Goals** : mesurer chaque étape (FR-018). Le critère des
15 minutes se juge en phase 6 ; RS-10 dit le risque.

**Constraints** : aucun secret demandé ni gardé ; aucune commande cloud ; aucun
push sans confirmation ; la CLI ne lance qu'une liste fermée de commandes, à
valider par [SECU] (RS-07) ; l'agent n'écrit que sous `docs/adr/` et dans la
spec avec accord.

**Scale/Scope** : huit questions par défaut, cinq combinaisons, de deux à six
ADR par projet, quatre nouvelles commandes de CLI (`doctor`, `answers`,
`check`, `adr-check`), plus `commit`.

## Constitution Check

Constitution 2.0.0, relue le 2026-12-05.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | Chaque commande de CLI suit son test en rouge ; la CI rendue se rejoue dans la matrice ; les skills s'évaluent si `plugin eval` est disponible, sinon par un essai de bout en bout noté |
| II. Spec abstraite, catalogue concret | respecté | `answers` n'écrit que des briques abstraites ; `celian validate` tourne sur la spec écrite |
| III. Hébergement choisi, open source ailleurs | respecté, réduit au MVP | Règles R0 à R4 écrites et testées sur un catalogue de test ; au MVP, une seule option couverte par brique (décision de Lucas du 2026-12-05) |
| IV. Catalogue traçable | respecté | Les ADR du projet reprennent licence, gouvernance, date et source depuis le catalogue ; `adr-check` le vérifie |
| V. Gouvernance ouverte d'abord | sans objet | Aucune techno ajoutée au blueprint |
| VI. Récent mais éprouvé | respecté | Aucune dépendance nouvelle dans la CLI sans source et délai |
| VII. Une commande pour démarrer | renforcé | La commande d'entrée mène au `task up` validé |
| VIII. Aucun fait de mémoire | respecté | Faits de Claude Code lus à sa documentation (R1), points non vérifiés listés |
| IX. Aucun secret dans le dépôt | respecté | Aucune question de secret (test), réponses sans secret, scan du rendu |
| X. Aucune dépense cloud sans accord | respecté | Aucune commande cloud ; pour GCP, renvoi au guide |

Gate franchie, sans dérogation.

## Project Structure

### Documentation (this feature)

```text
specs/004-claude-code-plugin/
├── spec.md
├── plan.md
├── research.md              RS-01 à RS-10
├── research/                annexes R1 à R3
├── data-model.md
├── contracts/cli-plugin.md
├── quickstart.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
.claude-plugin/marketplace.json      place de marché de CELIAN
plugin/.claude-plugin/plugin.json    manifeste, engines
plugin/skills/start/SKILL.md          commande d'entrée : doctor, entretien, génération
plugin/skills/check/SKILL.md          validation et boucle
plugin/skills/deliver/SKILL.md        premier commit, dépôt distant, push
plugin/skills/update/SKILL.md         mise à jour (US-011)
plugin/bin/celian                     clone figé et lancement de la CLI
plugin/data/questions.yaml            entretien
plugin/data/prerequisites.yaml        prérequis
plugin/data/out-of-scope.yaml         réponses hors MVP
cli/src/celian/                       doctor.py, answers.py, check.py, adr.py, commit.py
tests/cli/                            tests de ces commandes
blueprints/saas-b2b/                  CI rendue corrigée (RS-09), docs/adr/ du projet
tests/matrix/, .github/workflows/blueprint-matrix.yml   partie qui rejoue la CI rendue
```

## Étapes livrables

Méthode de CLAUDE.md : un worktree par étape, rouge en local avec le seul test
visé, une PR en fin de lot.

| Étape | Porteur | Contenu | Dépend de |
| --- | --- | --- | --- |
| 29 | [OPS] | RS-09 : CI rendue avec ses outils, et partie de matrice qui la rejoue | aucune |
| 30 | [DEV] | RS-03 : `celian doctor` et `prerequisites.yaml`, test contre le README | aucune |
| 31 | [DEV] | RS-04, RS-05 : `questions.yaml`, `celian answers`, règles d'hébergement, `out-of-scope.yaml` | aucune |
| 32 | [DEV] | RS-06 : ADR du projet, partie factuelle rendue par la CLI, `celian adr-check` | 31 |
| 33 | [DEV] | RS-07 : `celian check`, arbre de référence, compteur, codes 0 à 3 | 29 ; verdict [SECU] sur la liste fermée |
| 34 | [DEV] | RS-08 : `celian commit` | 33 |
| 35 | [DEV] | RS-01, RS-02 : `plugin/`, place de marché, `bin/celian`, skills | 30 à 34 |
| 36 | [QA] | évaluations des skills (`plugin eval` ou essai noté), FR-018 mesure des étapes | 35 |
| 37 | [SECU] | relecture du lot, liste fermée des commandes | 29 à 36 |
| 38 | DSI | fusion, push, PR ; essai de bout en bout par Lucas (livraison) | 37 |

## Matrice de validation (principe I)

| Exigence | Preuve |
| --- | --- |
| FR-002 | tests de `doctor`, comparaison au README |
| FR-003 à FR-008, FR-017 | tests de `answers` sur `questions.yaml`, aucun secret, hors MVP comparé au PRD |
| FR-006 | règles R0 à R4 sur un catalogue de test ; au MVP, `managed` partout |
| FR-009 à FR-012 | tests de `check` : codes 0 à 3, zone d'écriture, compteur |
| FR-013 | `adr-check` dans les deux sens et sur les faits |
| FR-014 | tests de `commit` ; essai de livraison par Lucas |
| FR-015 | aucune commande cloud dans le diff ni dans les skills |
| FR-018 | durées affichées et relevées à l'étape 36 |
| SC-002 | parcours sur les cinq exemples de spec |
| RS-09 | partie de matrice qui rejoue la CI rendue |

## Décisions prises par ce plan

| N° | Décision | Où |
| --- | --- | --- |
| D29 | plugin dans `plugin/`, place de marché dans le dépôt, `engines` 2.1.324 au moins | RS-01 |
| D30 | `bin/celian` tient un clone figé et lance la CLI | RS-02 |
| D31 | huit questions ; compte GitHub lu par le skill (`gh api user`) et passé à la CLI, qui ne lance jamais `gh` | RS-04 |
| D32 | un passage puis trois corrections ; l'agent n'écrit que sous `docs/adr/` et la spec avec accord ; codes 0 à 3 | RS-07 |
| D33 | profil du démarrage = profil du rendu ; critère mesuré sur une spec standard | spec, FR-009 |

## Risques suivis

| Risque | Conduite |
| --- | --- |
| CI rendue rouge au premier push (RS-09) | étape 29 en premier, preuve par une partie de matrice |
| Parcours au-delà de 15 minutes (RS-10) | mesure par étape ; décision à la GATE 6 |
| `plugin eval` indisponible | essai de bout en bout noté, rejoué à chaque lot |
| CLI qui lance d'autres outils que `git` | verdict [SECU] avant l'étape 33 |
| Liens des ADR vers un catalogue qui a changé | la CLI date le catalogue dans le verrou du projet (risque de R3) |

## Complexity Tracking

Aucune dérogation à la constitution.
