# Golden repos

Ce dossier porte les projets de référence de CELIAN. Aujourd'hui il n'en contient qu'un, `saas-b2b/`.

## `saas-b2b/` est un rendu

Depuis le 2026-12-03 (T094), `saas-b2b/` n'est plus édité à la main : c'est le rendu du blueprint `blueprints/saas-b2b/` pour la spec `schema/examples/valid/golden.yaml`. Il avait été construit à la main avant la mise en template, puis le blueprint a repris chacun de ses fichiers. Un test (`tests/blueprint/test_golden_equals_render.py`, T090) garde l'égalité octet pour octet, hors `.copier-answers.yml` et `celian.lock.yaml`, qui dépendent du commit et que `render.sh` ne copie pas.

Toute modification passe donc par le blueprint, puis par la régénération :

1. modifier `blueprints/saas-b2b/` (un gabarit, un fichier constant, l'inventaire `blueprints/saas-b2b-inventory.yaml` si un fichier apparaît ou change de nature) ;
2. committer : la CLI rend le commit `HEAD`, jamais l'arbre de travail ;
3. lancer `pre-commit run golden-render --hook-stage manual` (il appelle `scripts/golden/render.sh`), puis committer `golden/saas-b2b/` seul ;
4. `scripts/golden/compare.sh` rend dans un dossier neuf et nomme chaque fichier en écart. Le job `golden-render` de la CI le lance sur chaque PR : un golden modifié à la main, ou pas régénéré, le rend rouge.

Une PR de Renovate laisse `golden-render` rouge tant que personne n'a régénéré le golden sur sa branche et poussé (D15, `blueprints/README.md`). C'est voulu : Renovate lit le blueprint, pas le golden.

## Ce que le golden garde

Les contrôles de `saas-b2b/tests/` tournent sur le golden comme sur tout rendu (`task check`). Le golden reste le seul dépôt qui joue les jobs sur kind de CELIAN (`.github/workflows/golden-saas-b2b.yml`) : le projet généré a ses propres jobs, tirés du même blueprint.
