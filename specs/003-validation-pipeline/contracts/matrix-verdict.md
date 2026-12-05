# Contrat : verdict de la matrice

Spec : FR-006, FR-007, FR-015, US2. Décision : [research.md](../research.md),
RS-04. Détail et sources : [R3](../research/r3-verdict-liens.md), section 1.

## Workflow

`.github/workflows/blueprint-matrix.yml`, sur chaque PR vers `main` et sur chaque
push de `main`, sans filtre `paths:`.

| Job | Rôle | Nom de contexte |
| --- | --- | --- |
| `changes` | dit si la PR touche un fichier que la matrice vérifie | `changes` |
| parties statiques | génération par la CLI, `tests/run-static.sh`, tests de la combinaison | `matrix-static (<combinaison>)`, cinq |
| parties de démarrage | démarrage court sur kind | `matrix-boot (<combinaison>)`, trois : `local-lite`, `local-standard`, `both-lite` |
| épreuve de mise à jour | volets synthétique et réel, RS-06 | `matrix-update` |
| rejeu de la CI d'un rendu | job `pre-commit` du `ci.yml` rendu, avec ses seuls outils (spec 004, T002, RS-09) | `matrix-ci (<combinaison>)`, deux : `both-standard`, `gcp-only` |
| verdict | `if: always()`, `needs:` toutes les parties et `changes` | `blueprint-matrix` |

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

## Test

`tests/ci/matrix-verdict-test.sh`, sans réseau ni moteur de conteneurs, sur le
modèle de `tests/ci/e2e-split-test.sh` :

- chaque ligne du tableau ci-dessus ;
- la forme du workflow : le verdict garde le nom exigé, tourne avec
  `if: always()`, attend chaque partie, et aucune partie ne prend son nom ;
- `.github/rulesets/main.json` exige `blueprint-matrix`.

## Ruleset

`.github/rulesets/main.json` reçoit `{"context": "blueprint-matrix"}` et
`{"context": "gcp-on-kind"}`, ce dernier après la vérification de RS-03. Lucas
lance `scripts/github/apply-settings.sh` une fois la PR fusionnée ; un agent
compare ensuite le ruleset en ligne au fichier.
