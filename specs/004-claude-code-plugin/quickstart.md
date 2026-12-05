# Guide de validation : plugin Claude Code

## Prérequis

Claude Code 2.1.324 au moins, les outils de `plugin/data/prerequisites.yaml`,
aucun identifiant cloud.

## Installer depuis le dépôt de CELIAN

```text
/plugin marketplace add Endikk/CELIAN
/plugin install celian@celian
```

## Parcours

1. `/celian:start` : `doctor`, puis l'entretien (huit questions par défaut),
   puis la spec montrée.
2. La génération et les ADR suivent ; `/celian:check` lance la boucle.
3. `/celian:deliver` fait le premier commit, propose le dépôt GitHub et ne
   pousse qu'après confirmation.

Attendu : chaque étape affiche sa durée ; aucune question ne demande de secret ;
le dépôt n'est annoncé prêt que si `celian check` rend 0.

## Sans le plugin

Chaque commande se teste par la CLI, avec le seul test visé :

```text
PYTEST_ADDOPTS="-k 'doctor or answers or check or adr or commit'" pre-commit run cli-tests --all-files
```

## Essai de bout en bout

Par Lucas, sur son poste : les réglages de CELIAN interdisent aux agents
`git remote add` et un push vers une URL. Le résultat se note dans `tasks.md`.
