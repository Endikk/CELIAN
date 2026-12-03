# Implementation Plan: pipeline de validation blueprint et cible

**Branch**: `docs/spec-003-validation-pipeline` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-validation-pipeline/spec.md`

## Summary

La phase 4 fait de la matrice des cinq combinaisons un verdict unique, exigé sur
`main`, qui prouve pour chaque rendu ce qu'il doit prouver : contrôles statiques
pour les cinq, démarrage court sur kind pour trois, identité de la couche `gcp`
avec celle du golden repo pour `both-lite` et `gcp-only`, mise à jour de N à N+1
par une nouvelle commande `celian update`. Elle ferme en chemin quatre défauts
des rendus : un projet `lite` qui choisit `standard` et appelle un script absent
(D23), des scripts qui lisent des variables jamais affectées en `gcp-only`
(E14-11), des liens morts (D6) et un `_src_path` qui garde le chemin du poste
(question 12 de la GATE 3).

## Technical Context

Aucune version n'est écrite de mémoire. Chacune renvoie à un ADR, à une annexe
de [research.md](research.md) ou à un fichier du dépôt.

**Language/Version** : Python de la CLI, inchangé depuis la spec 002, figé par
`cli/requirements.lock` ; bash pour les scripts de CI, compatible avec le bash
3.2 de macOS comme le golden repo ; YAML de GitHub Actions.

**Primary Dependencies** :

| Brique | Version et référence | Source |
| --- | --- | --- |
| Copier | 9.19.1, empreintes égales au `RECORD` du paquet installé | R2, Sources ; ADR-002, conditions 1 et 2 |
| kind, kubectl | 0.33.0 et 1.36.6, vérifiés par somme | `scripts/ci/install-kind-kubectl.sh` ; R1, Q1 |
| Task, conftest, kubeconform, tofu, trivy, kustomize | versions du golden repo | `tests/tools/install.sh` ; R1, Q1 |
| shellcheck | 0.11.0, hook du dépôt | `.pre-commit-config.yaml` ; R3, 3.4 |

**Storage** : aucun. Rendus en dossiers temporaires, clusters kind jetables.

**Testing** : pytest par les hooks `cli-tests` et `blueprint-tests`, jamais à la
main ; tests bash de `tests/ci/` ; parties de la matrice dans la CI. Le rouge se
prouve en local avec le seul test visé
(`PYTEST_ADDOPTS="-k '<test>'" pre-commit run blueprint-tests --all-files`),
jamais avec toute la suite.

**Target Platform** : runners `ubuntu-latest` de GitHub, gratuits sur un dépôt
public ; poste macOS de Lucas pour le rouge local, sans kind.

**Project Type** : outil en ligne de commande, son modèle de génération et sa CI.

**Performance Goals** : mesurer, ne pas promettre (SC-007). Ordre de grandeur de
R1, Q3 : partie de démarrage court de 150 à 165 s en `lite`, de 240 à 260 s en
`standard`.

**Constraints** : aucune ressource cloud, aucun identifiant GCP, aucune machine
payante (FR-016) ; aucun réseau pendant l'épreuve de mise à jour ; aucune
confiance accordée à Copier ; `--no-verify` interdit, seul `SKIP=<hook>` permis ;
aucune relance aveugle d'un job en échec.

**Scale/Scope** : un blueprint, cinq combinaisons, neuf parties de matrice
(cinq statiques, trois démarrages, une épreuve de mise à jour en deux volets), un
verdict, une commande de CLI.

Aucun marqueur NEEDS CLARIFICATION ne reste. Les points non vérifiés ont un
porteur et une tâche (research, dernière section).

## Constitution Check

Constitution 2.0.0, relue le 2026-12-03.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | renforcé | C'est l'objet de la phase : chaque combinaison démarre ou prouve son identité, la mise à jour se rejoue à chaque PR, le verdict est exigé. Chaque correction suit son test en rouge, dans un commit séparé |
| II. Spec abstraite, catalogue concret | respecté | Aucun changement de la spec v1 ni de la résolution ; la mise à jour recalcule les réponses depuis la spec du projet |
| III. Hébergement choisi, open source ailleurs | sans objet | Aucune brique ni option ajoutée |
| IV. Catalogue traçable | respecté | Lot parallèle de la spec 002 ; E5a-36 rend bloquants trois champs ouverts d'`identity` sur `gcp` (décision de Lucas du 2026-12-03) |
| V. Gouvernance ouverte d'abord | respecté | Aucun outil nouveau ; Renovate reste à juger par [SECU] avant installation |
| VI. Récent mais éprouvé | respecté | Aucune version ajoutée ; le périmètre de `minimumReleaseAge` se relit à la source avant d'installer Renovate (RS-09) |
| VII. Une commande pour démarrer | renforcé | Le démarrage court prouve `task up` sur trois rendus de plus ; D23 corrige le `task up` d'un projet `lite` |
| VIII. Aucun fait de mémoire | respecté | Quatre recherches sourcées en annexe ; tout point non lu à la source est listé avec son porteur |
| IX. Aucun secret dans le dépôt | respecté | La mise à jour ne lit aucun secret ; l'adresse publique remplace le chemin du poste dans `_src_path` ; Betterleaks inchangé |
| X. Aucune dépense cloud sans accord | respecté | Aucune commande cloud ; E5a-33 reste une recherche en lecture seule |

Gate franchie, sans dérogation.

## Project Structure

### Documentation (this feature)

```text
specs/003-validation-pipeline/
├── spec.md
├── plan.md                 ce fichier
├── research.md             décisions RS-01 à RS-10
├── research/               annexes sourcées R1 à R4
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli-update.md
│   └── matrix-verdict.md
├── checklists/requirements.md
└── tasks.md                /speckit-tasks
```

### Source Code (repository root)

```text
cli/src/celian/            update.py (nouveau), generate.py (_src_path, _commit, GIT_DIR)
tests/cli/                 tests de update, de _src_path et de _commit
blueprints/saas-b2b/       D23 (profil lite), E14-11, D6
tests/blueprint/           test_layer_gcp.py (both-lite, gcp-only), test_layer_common.py (k8s/)
tests/matrix/              test_render_links.py, test_render_calls.py
scripts/ci/                matrix-verdict.sh, boot-render.sh, e2e-verdict.sh (nom en argument)
tests/ci/                  matrix-verdict-test.sh
.github/workflows/         blueprint-matrix.yml (nouveau), ci.yml (matrice retirée)
.github/actions/           actions composites locales des parties
.github/rulesets/main.json blueprint-matrix, gcp-on-kind
golden/saas-b2b/           régénéré, jamais édité à la main
```

## Conception

### Démarrage court

Un job par rendu, à cause des ports fixes (RS-01). `scripts/ci/boot-render.sh`
reprend la garde et le HOME jetable de `local/tests/e2e/run.sh`, lance
`task up` dans le rendu, lit les pods non prêts, interroge `/api/healthz`, et
finit par `task down`. Le profil est celui du rendu, sans `PROFILE` forcé : c'est
la preuve de D23.

### Profil d'un rendu `lite` (D23)

Le profil standard n'existe pas dans un rendu `lite`. Le gabarit écrit dans le
rendu les profils qu'il contient ; `choose_profile` ne retient que ceux-là, et
refuse `PROFILE=standard` en le disant. Les tâches qui appellent un script
`standard` deviennent conditionnelles. La CI rendue d'un projet `lite` n'exige
plus `e2e-standard` ni `offline-standard`. Le golden, rendu `standard`, ne change
pas de comportement.

### Identité des couches `gcp` (D25)

`both-lite` et `gcp-only` entrent dans les cas de `test_layer_gcp.py`, et
`test_layer_common.py` s'étend à `k8s/`. La couche `gcp` du golden passe E16 dans
`gcp-on-kind`, qui entre au ruleset une fois RS-03 vérifié.

### Verdict (D24)

Voir [contracts/matrix-verdict.md](contracts/matrix-verdict.md). Les parties
statiques quittent `ci.yml` pour le workflow dédié ; leurs étapes communes
passent par des actions composites locales.

### Mise à jour (D26)

Voir [contracts/cli-update.md](contracts/cli-update.md) et RS-05, RS-06. La
génération écrit désormais l'adresse publique dans `_src_path` et le SHA complet
dans `_commit` ; deux tests existants sont à réécrire en conséquence
(`test_golden_equals_render.py:60-74`, `test_packaging.py:101`, R2, Q7).

### Liens et appels (D27, D28)

Voir RS-07 et RS-08. Les deux tests tournent sur les cinq rendus dans le job
`cli`, sauf le contrôle shellcheck, qui tourne dans la partie statique.

## Étapes livrables

Méthode de CLAUDE.md : chaque agent travaille dans son worktree et committe en
local, test en rouge puis code, dans deux commits. Le rouge se prouve avec le seul
test visé. Personne ne pousse : le DSI fusionne les branches d'un coup, régénère
le golden une seule fois, pousse, et la CI trouve les échecs. [SECU] relit le lot
une fois.

| Étape | Porteur | Contenu | Dépend de |
| --- | --- | --- | --- |
| 15 | [DEV] | D23 : profil d'un rendu `lite`, tâches conditionnelles, CI rendue d'un projet `lite` | aucune |
| 16 | [DEV] | D27, D28 : `test_render_links.py`, `test_render_calls.py`, correction des liens de `docs/blueprint.md`, E14-11 | aucune |
| 17 | [DEV] | D26 : `celian update`, `_src_path`, `_commit`, `GIT_DIR` | aucune |
| 18 | [QA] | D25 : `both-lite` et `gcp-only` dans les tests d'identité ; vérification de RS-03 | aucune |
| 19 | [OPS] | D24 : `blueprint-matrix.yml`, parties, `boot-render.sh`, `matrix-verdict.sh` et son test, ruleset | 15 et 17 pour les parties de démarrage et de mise à jour, en fusion de fin de lot |
| 20 | [OPS] | RS-10 : recherche sur le jeton du cache sur GKE (E5a-33), lecture seule | aucune |
| 21 | [ARCHI] | E5a-36 : trois champs d'`identity` sur `gcp` en `blocking: true` ; E5a-13 noté | aucune |
| 22 | [SECU] | relecture du lot ; verdict Renovate (RS-09) ; scan d'images en `gcp-only` (RS-08) | 15 à 21 |
| 23 | DSI | fusion du lot, golden régénéré, push, PR, CI ; mesure de SC-007 sur trois runs | 15 à 22 |
| 24 | Lucas | `apply-settings.sh` après la fusion ; installation de Renovate si [SECU] l'accepte | 23 |

Les étapes 15 à 21 tournent en parallèle. Les étapes 15, 16 et 17 touchent toutes
le blueprint : chacune committe sans régénérer le golden, que le DSI régénère une
fois à l'étape 23.

## Matrice de validation (principe I)

| Exigence | Preuve |
| --- | --- |
| FR-001 | `matrix-static (<combinaison>)`, cinq |
| FR-002, FR-017 | `matrix-boot (<combinaison>)`, trois, sans `PROFILE` forcé ; test sans cluster de D23 |
| FR-003, FR-004 | `test_layer_gcp.py`, cas `both-lite` et `gcp-only` ; `gcp-on-kind` exigé |
| FR-005 | `e2e-lite`, `e2e-standard`, `gcp-on-kind`, inchangés |
| FR-006, FR-015 | `tests/ci/matrix-verdict-test.sh` |
| FR-007, SC-002 | comparaison du ruleset en ligne au fichier, après `apply-settings.sh` |
| FR-008, FR-009, FR-011 | tests de `tests/cli/` pour `update`, `_src_path`, `_commit` |
| FR-010, SC-004 | `matrix-update`, deux volets |
| FR-012 | `test_render_calls.py` et shellcheck `SC2154` dans la partie statique |
| FR-013 | `test_render_links.py` |
| FR-014, SC-008 | verdict écrit de [SECU] ; PR de Renovate menée au bout |
| FR-016, SC-009 | aucune commande cloud dans le diff ; `secrets (full history)` vert |
| SC-003 | défaut injecté dans un fichier conditionnel, essai noté dans `tasks.md` |
| SC-007 | durées des parties relevées sur trois runs, consignées |

## Décisions prises par ce plan

D23 à D28, du DSI le 2026-12-03, sauf D25, décision de Lucas. Elles entrent dans
`ROADMAP.md`, et D26 dans un complément de l'ADR-002 (forme de `_src_path` et de
`_commit`, code 3).

| N° | Décision | Où |
| --- | --- | --- |
| D23 | un rendu `lite` démarre toujours en `lite` | RS-02 |
| D24 | workflow dédié, parties explicites, verdict `blueprint-matrix` | RS-04 |
| D25 | identité des couches `gcp` au lieu d'E16 sur `gcp-only` ; `gcp-on-kind` exigé | RS-03 |
| D26 | `_src_path` public redirigé, `_commit` en SHA complet, code 3 | RS-05 |
| D27 | règle des liens d'un rendu | RS-07 |
| D28 | test des appels, correction de E14-11 | RS-08 |

## Ce qui n'est pas décidé ou pas mesuré

- La cible de durée de la matrice : elle se fixe après la mesure de SC-007.
- Les points de la dernière section de [research.md](research.md), chacun avec son
  porteur.
- Le choix entre l'app Renovate hébergée et Renovate auto-hébergé : à Lucas, après
  le verdict de [SECU].
- E5a-33 : la recherche de l'étape 20 prépare la décision, qui vient avant la
  GATE 6.

## Risques suivis par ce plan

| Risque | Effet | Conduite |
| --- | --- | --- |
| R-11, conflits de `copier update` | une mise à jour casse un projet modifié | `matrix-update` à chaque PR, code 3, suppressions détectées |
| Réseau des runners (`npm ci`, run 47153866293) | chaque partie de démarrage ajoute un risque d'échec réseau | message qui nomme l'étape ; aucune relance aveugle ; le relevé de SC-007 compte les échecs réseau |
| Adresse publique figée dans `_src_path` | un renommage ou une copie du dépôt casse la mise à jour | constante unique dans la CLI, test qui la lit ; à revoir à la publication |
| R-23, `_src_path` piégé | un fichier de réponses modifié fait cloner une autre source | contrôle d'égalité avant tout appel à Copier, protocole `file` seul |
| Fusion de fin de lot | trois branches touchent le blueprint | golden régénéré une seule fois par le DSI ; renommages vérifiés contre `.betterleaks.toml` avant fusion (E14-14) |

## Complexity Tracking

Aucune dérogation à la constitution.
