# Quickstart : valider la phase 3

Scénarios qui prouvent la fonctionnalité de bout en bout. Ils se jouent par `pre-commit` et par la CI : aucun interpréteur lancé à la main (consigne du `CLAUDE.md`). Les commandes `celian` de la section « À la main, pour Lucas » supposent la CLI installée par le poste de Lucas, hors session d'agent.

## Prérequis

- Dépôt cloné, `pre-commit install` fait, binaire Betterleaks dans le `PATH` (`bash golden/saas-b2b/tests/tools/install.sh <dossier hors dépôt> betterleaks`).
- Aucun cloud, aucun compte, aucun secret : la phase n'en demande pas.

## Scénario 1 : valider les exemples (US1)

1. `pre-commit run spec-check --all-files` passe chaque fichier de `schema/examples/valid/` à la CLI et attend « valid ».
2. Le même hook passe chaque fichier de `schema/examples/invalid/` et compare les chemins d'erreur à l'en-tête `# expect:` du fichier.
3. Attendu : 100 % des deux listes (SC-001) ; la spec à trois erreurs en rend trois en une passe (SC-002).

## Scénario 2 : hébergement des briques (US3)

1. `pre-commit run cli-tests --all-files`, groupe `resolve` : une spec `gcp` sans mode, avec une raison vide, avec `self-hosted` pour une brique dont l'option libre est `not-covered`.
2. Attendu : chaque cas refusé avec sa règle (`[not-covered]`, `[not-offered]`), la spec complète acceptée.

## Scénario 3 : générer deux fois (US2)

1. Le test de génération rend `schema/examples/valid/golden.yaml` deux fois dans deux dossiers temporaires, puis compare les arbres.
2. Attendu : arbres identiques (SC-003). Le test rend ensuite la seconde spec, au nom différent, et cherche `saas-b2b` (SC-006).

## Scénario 4 : golden repo et blueprint (US5)

1. Le job `golden-render` de la CI régénère le golden repo et le compare à `golden/saas-b2b/`.
2. Attendu : aucun fichier différent hors `.copier-answers.yml` (SC-004). Une modification à la main du golden repo fait échouer le job en nommant le fichier.

## Scénario 5 : combinaisons (US6)

1. Le job `blueprint-matrix` de la CI rend les cinq combinaisons de [data-model.md](data-model.md), passe les tests de chemins, et lance sur la combinaison complète en `standard` les jobs du golden repo sans cloud.
2. Attendu : 5 sur 5 (SC-005), 0 fichier d'une couche qui nomme un service d'une autre.

## Scénario 6 : schéma C4 (US4)

1. Le test de structure du module C4 passe sur les cinq combinaisons : mots-clés permis, identifiants uniques, relations valides.
2. Lucas ouvre `docs/architecture.md` du golden repo sur GitHub, une fois la branche poussée par le DSI.
3. Attendu : les diagrammes s'affichent. Sinon, le repli en `flowchart` s'applique (H10).

## Scénario 7 : catalogue (US7)

1. `pre-commit run catalog-check --all-files` et `pre-commit run catalog-check-tests --all-files` passent sur le catalogue complété.
2. Attendu : cinq entrées de plus, aucune erreur, la liste des échéances écrite (SC-008).

## Scénario 8 : refus de l'environnement et du blueprint (US2, scénario 7)

1. Le groupe `guards` de `cli-tests` simule Copier sous le plancher, Jinja2 sous le plancher, un blueprint avec `_tasks`, un `vcs_ref` en étiquette.
2. Attendu : refus avec le numéro de condition de l'ADR-002 en cause, code de sortie 2.

## À la main, pour Lucas

- `celian validate schema/examples/valid/golden.yaml` doit afficher `ok`.
- `celian generate schema/examples/valid/golden.yaml /tmp/mon-projet` doit créer le dépôt en moins de la durée mesurée par la tâche T104, et `docs/architecture.md` doit contenir les diagrammes.
- Ouvrir `docs/architecture.md` sur GitHub et confirmer l'affichage des diagrammes.
- Lire le rapport de mesure de la charge de relecture du catalogue (T041) et dire si elle se tient.
