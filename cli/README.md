# celian, la CLI

Deux commandes : `validate` vérifie une spec de projet, `generate` rend un
projet depuis le blueprint. Le nom de l'exécutable et des commandes est
provisoire, les noms définitifs se fixent en phase 5 (ADR-003).

Contrat complet : [contracts/cli.md](../specs/002-blueprint-spec-cli/contracts/cli.md).

## Prérequis

- Python 3.12 au moins (`requires-python` de `pyproject.toml`). Les versions
  plus anciennes sont refusées au démarrage, code 2.
- Git, pour l'initialisation du dépôt généré et pour la lecture du blueprint.
- Copier à partir de 9.19.1 et Jinja2 à partir de 3.1.6 : le paquet les tire,
  la CLI refuse de démarrer en dessous (ADR-002, condition 1).

Le paquet n'est pas publié. Tant que la phase 5 ne l'a pas fait, l'installation
part d'un clone du dépôt de CELIAN, et la commande `generate` ne rend que le
blueprint de ce clone.

## Installation

Par pipx. Selon la page d'accueil de pipx, il accepte « any source pip
supports: local directories, wheels, and git URLs »
(<https://pipx.pypa.io/stable/>, lue le 2026-12-02) :

```bash
pipx install ./cli
```

Par uv. L'argument de `uv tool install` est un paquet
(<https://docs.astral.sh/uv/reference/cli/>, lue le 2026-12-02) ; la forme avec
un chemin local n'est pas confirmée par cette page, à vérifier avant de la
mettre en avant :

```bash
uv tool install ./cli
```

uv sait aussi télécharger son propre Python. Pour qu'il utilise celui du poste,
l'option `--no-python-downloads` existe : « Disable automatic downloads of
Python » (même page, section `uv tool install`) :

```bash
uv tool install --no-python-downloads ./cli
```

Pour ne pas passer par uv du tout, installer Python 3.12 ou plus depuis
python.org ou depuis la distribution, puis pipx. La CLI n'importe ni n'appelle
uv nulle part (ADR-003, condition 1).

## `celian validate`

```bash
celian validate <spec> [--catalog DIR] [--schema FILE]
```

Lit la spec, la valide contre le schéma, applique les règles, puis la résout
contre le catalogue. Ne crée aucun fichier.

- code 0 : `ok: <spec>: valid, N bricks resolved` ;
- code 1 : une ligne `error: ...` par erreur, sur la sortie d'erreur ;
- code 2 : l'environnement refuse (Python, Copier ou Jinja2 sous le plancher,
  schéma ou catalogue illisible).

Un champ ouvert qui ne bloque pas sort en `warning: <brique> on <cible>:
<champ> open, owner <porteur>`, sans changer le code.

## `celian generate`

```bash
celian generate <spec> <destination> [--blueprint-ref SHA]
```

Fait `validate`, puis rend le blueprint dans `<destination>`, qui n'existe pas
ou est vide. Le rendu se fait dans un dossier voisin, puis prend le nom de la
destination : un échec laisse la destination comme elle était.

Le dépôt rendu contient :

- `celian.spec.yaml`, la spec copiée octet pour octet ;
- `celian.lock.yaml`, le SHA du blueprint, la version du schéma et l'option
  résolue de chaque brique avec sa date de vérification ;
- un dépôt Git initialisé, sans commit.

Chaque étape affiche sa durée (`step render: 0.482 s`). `--blueprint-ref` est un
SHA de commit complet de 40 caractères, par défaut le `HEAD` du dépôt qui porte
la CLI. Une étiquette, une branche ou un SHA abrégé est refusé.

Les refus de `generate` sont de code 2 et nomment leur condition :

- version de Copier, de Jinja2 ou de Python sous le plancher ;
- source qui n'est pas le blueprint du dépôt de CELIAN ;
- `--blueprint-ref` qui n'est pas un SHA complet ;
- `_tasks`, `_migrations` ou `_jinja_extensions` dans le blueprint, un
  `!include` ou un `_templates_suffix` dans son `copier.yml` ;
- destination qui n'est pas vide.

Copier tourne sans confiance (`unsafe` faux, aucune option `--trust`), avec un
fichier de réglages temporaire sans liste `trust`, quel que soit celui du poste
(ADR-002, conditions 5 et 7).

## Ce que la CLI ne fait pas

- Pas de `update` : la mise à jour d'un projet est de la phase 4.
- Aucun appel à `tofu`, `gcloud`, `kubectl` ni `docker`, aucune connexion réseau,
  aucune lecture de secret. Le seul processus lancé est `git`.
- Pas d'entretien ni de modèle de langage : la CLI part d'une spec déjà écrite.
- Pas de premier commit dans le projet rendu : il est de la phase 5.
