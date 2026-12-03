# Guide de validation : pipeline de validation blueprint et cible

Comment prouver que la phase 4 tient la spec. Les contrats sont dans
[contracts/](contracts/), les règles dans [research.md](research.md).

## Prérequis

- Un clone de CELIAN avec `pre-commit install` fait.
- Les outils du dépôt dans le `PATH`, dont Betterleaks
  (`bash golden/saas-b2b/tests/tools/install.sh <dossier> betterleaks`).
- Aucun identifiant GCP, aucun cluster ouvert vers GKE.

## Sur le poste, sans cluster

Ce qui se prouve en local, avec le seul test visé, jamais avec toute la suite
`blueprint-tests`.

| Scénario | Commande | Attendu |
| --- | --- | --- |
| Profil d'un rendu `lite` (D23) | `PYTEST_ADDOPTS="-k 'lite_profile'" pre-commit run blueprint-tests --all-files` | vert ; rouge sur `main` avant l'étape 15 |
| Liens des cinq rendus (D27) | `PYTEST_ADDOPTS="-k 'render_links'" pre-commit run blueprint-tests --all-files` | vert ; rouge sur les rendus avec `gcp` avant l'étape 16 |
| Appels des cinq rendus (D28) | `PYTEST_ADDOPTS="-k 'render_calls'" pre-commit run blueprint-tests --all-files` | vert ; rouge en `lite` et en `gcp-only` avant les étapes 15 et 16 |
| Identité des couches `gcp` (D25) | `PYTEST_ADDOPTS="-k 'test_layer_gcp'" pre-commit run blueprint-tests --all-files` | vert pour `both-lite`, `gcp-only` et le golden |
| `celian update` (D26) | `PYTEST_ADDOPTS="-k 'update'" pre-commit run cli-tests --all-files` | vert, refus et code 3 compris |
| Verdict de la matrice (D24) | `bash tests/ci/matrix-verdict-test.sh` | chaque cas du contrat |

Les noms de tests `-k` sont ceux que `tasks.md` fixera.

## Dans la CI

1. Ouvrir une PR qui touche le blueprint. Le workflow `blueprint-matrix.yml`
   lance ses neuf parties, puis le verdict `blueprint-matrix`.
2. Attendu : `matrix-static` vert pour les cinq combinaisons, `matrix-boot` vert
   pour `local-lite`, `local-standard` et `both-lite`, `matrix-update` vert sur ses
   deux volets, verdict vert.
3. SC-003 : sur une branche d'essai, casser un fichier que seul le rendu
   `local-lite` contient. Attendu : `matrix-boot (local-lite)` ou
   `matrix-static (local-lite)` rouge, les autres parties vertes, verdict rouge qui
   nomme la partie. L'essai se note dans `tasks.md`, puis la branche se ferme.
4. SC-007 : relever la durée de chaque partie sur trois runs verts, la consigner.

## Après la fusion

1. Lucas lance `scripts/github/apply-settings.sh`.
2. Un agent compare le ruleset en ligne au fichier :
   `gh api repos/Endikk/CELIAN/rulesets/<id>` contre `.github/rulesets/main.json`.
   Attendu : `blueprint-matrix` et `gcp-on-kind` exigés, listes identiques.

## Mise à jour d'un projet, à la main

Pour voir le parcours de US3 hors de la CI, sur un projet généré et commité :

```text
celian update <dossier>
```

Attendu, selon [contracts/cli-update.md](contracts/cli-update.md) : code 0 sans
conflit, code 3 avec une ligne `conflict: <fichier>` par conflit, code 2 et rien
d'écrit sur un dépôt sale.
