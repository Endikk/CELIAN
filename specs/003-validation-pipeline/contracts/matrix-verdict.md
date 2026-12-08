# Contrat : verdict de la matrice

Spec : FR-006, FR-007, FR-015, US2. Décision : [research.md](../research.md),
RS-04. Détail et sources : [R3](../research/r3-verdict-liens.md), section 1.

## Workflow

`.github/workflows/blueprint-matrix.yml`, sur chaque PR vers `main`, chaque
nuit sur `main` et à la demande, sans filtre `paths:`. Un push de `main` ne la
lance plus (lot 6). Un job par type de partie, avec une `strategy.matrix` de
ses combinaisons.

| Job | Rôle | Nom de contexte |
| --- | --- | --- |
| `changes` | dit si la PR touche un fichier que la matrice vérifie | `changes` |
| parties statiques | génération par la CLI, `tests/run-static.sh`, tests de la combinaison | `matrix-static (<combinaison>)`, cinq |
| parties de démarrage | démarrage court sur kind | `matrix-boot (<combinaison>)`, trois : `local-lite`, `local-standard`, `both-lite` |
| épreuve de mise à jour | volets synthétique et réel, RS-06 | `matrix-update` |
| rejeu de la CI d'un rendu | job `pre-commit` du `ci.yml` rendu, avec ses seuls outils (spec 004, T002, RS-09) | `matrix-ci (<combinaison>)`, cinq (E29-6) |
| épreuve du plugin | parcours du plugin joué par la CLI (spec 004, T019) | `matrix-trial (<combinaison>)`, cinq |
| verdict | `if: always()`, `needs:` chaque type de partie et `changes`, puis les jobs du run lus par l'API | `blueprint-matrix` |

Le nom `blueprint-matrix` passe des parties au verdict. Aucune partie ne porte ce
nom.

## Script du verdict

`scripts/ci/matrix-verdict.sh <résultat de changes> <code touché> <partie>=<résultat>...`

| Entrée | Sortie |
| --- | --- |
| toutes les parties `success` | code 0 |
| une partie `failure`, `cancelled` ou absente | code 1, une ligne `blueprint-matrix: <partie>: <résultat>` par partie |
| parties `skipped`, `changes` en `success` et code non touché | code 0, `blueprint-matrix: no file checked by the matrix changed` |
| parties `skipped` pour une autre raison, ou `changes` en échec | code 1 |

`scripts/ci/e2e-verdict.sh` reçoit le nom du contrôle en argument, pour que ses
messages ne disent plus « e2e-lite » quand `e2e-standard` l'appelle. Le script de
la matrice réutilise ses règles.

`needs` ne donne qu'un résultat par type de partie, et GitHub ne documente pas
comment il fusionne les combinaisons (S45-1). Quand le code change, une seconde
étape lit donc les jobs du run (`gh api --paginate
repos/$REPO/actions/runs/$RUN_ID/jobs`, filtre `latest` par défaut), avec un
jeton `contents: read` et `actions: read`. `scripts/ci/matrix-jobs.sh` lit les
lignes `<nom>\t<conclusion>` et exige les 19 jobs de sa liste, chacun une fois
et en `success`. Un job absent, en double, sans conclusion ou inconnu fait
échouer le contrôle, avec une ligne `blueprint-matrix: <job>: <problème>`.

## Test

`tests/ci/matrix-verdict-test.sh`, sans réseau ni moteur de conteneurs, sur le
modèle de `tests/ci/e2e-split-test.sh` :

- chaque ligne du tableau ci-dessus ;
- `matrix-jobs.sh` sans réseau : tout vert, une combinaison annulée, absente,
  en double, un nom inconnu ; sa liste égale les entrées des matrices du
  workflow, vérifiée par `tests/ci/matrix-workflow-test.sh` ;
- la forme du workflow : le verdict garde le nom exigé, tourne avec
  `if: always()`, attend chaque partie, et aucune partie ne prend son nom ;
  ses valeurs passent par `env:`, jamais en expression dans `run:` ;
- `.github/rulesets/main.json` exige `blueprint-matrix`.

## Ruleset

`.github/rulesets/main.json` reçoit `{"context": "blueprint-matrix"}` et
`{"context": "gcp-on-kind"}`, ce dernier après la vérification de RS-03. Lucas
lance `scripts/github/apply-settings.sh` une fois la PR fusionnée ; un agent
compare ensuite le ruleset en ligne au fichier.
