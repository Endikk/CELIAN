# Blueprints

Ce dossier contient les blueprints de CELIAN. Aujourd'hui il y en a un :
`saas-b2b/`, rendu par Copier. Ce fichier dit comment l'éditer. Il ne recopie
ni la liste des fichiers ni les règles : il renvoie aux documents qui les
tiennent.

État au 2026-12-02. Les étapes 9 à 13 de la spec 002 écrivent encore dans ce
dossier : ce qui en dépend est marqué « à confirmer à l'intégration ».

## Ce qu'est le blueprint

`blueprints/saas-b2b/` est la racine du rendu. Le `copier.yml` de la racine du
dépôt le désigne par `_subdirectory`. Il n'y a pas de couche `common/` : la
couche commune est la racine du rendu, et les couches `local/` et `gcp/` sont
des dossiers conditionnels selon les cibles de la spec.

Le blueprint est le projet de référence `golden/saas-b2b/`, devenu modèle. La
disposition fait foi dans
[le contrat de disposition](../specs/002-blueprint-spec-cli/contracts/blueprint-layout.md).

La CLI donne toutes les réponses de Copier sous forme de données, rien n'est
demandé à l'écran. Les noms de ces réponses sont dans `copier.yml`.

## Éditer le blueprint

1. Écrire d'abord le test qui échoue, dans `tests/blueprint/` (ou
   `tests/matrix/` pour la génération croisée).
2. Modifier le fichier du blueprint. Un fichier se classe dans
   [l'inventaire](saas-b2b-inventory.yaml) : si le fichier est nouveau, le
   motif qui le couvre s'y ajoute, sinon le test de l'inventaire échoue.
3. Lancer le hook `blueprint-tests` (`pre-commit run blueprint-tests`).
4. Régénérer le golden repo (section suivante) et committer les deux
   ensemble.

Une valeur propre au projet (nom, cible, profil, identifiant GCP) devient une
variable. Une valeur du blueprint (version de Kubernetes, de Postgres, du
cache) reste une constante, que Renovate met à jour avec ses digests.

## Régénérer le golden repo

Le golden repo n'est plus écrit à la main : c'est un rendu du blueprint, avec
des réponses fixes. Après toute modification du blueprint, on le régénère.

La commande est `scripts/golden/render.sh`, que lance le hook manuel :

```sh
pre-commit run golden-render --hook-stage manual
```

Le script et le hook existent (T092, T093) : la CLI rend le commit `HEAD`, donc on
committe le blueprint d'abord, puis on lance le hook, puis on committe
`golden/saas-b2b/` seul. Le job `golden-render` de la CI rend dans un dossier neuf
et nomme chaque fichier en écart.

Ne modifie jamais `golden/saas-b2b/` à la main : la prochaine régénération
efface le changement, et `golden-render` le refuse.

Renovate lit le blueprint, pas le golden (D15) : ses gestionnaires visent
`blueprints/saas-b2b/` et `golden/**` est ignoré. Une PR de Renovate laisse donc
`golden-render` rouge, tant que personne n'a lancé le hook sur sa branche et
poussé le golden régénéré. C'est voulu : le golden suit le blueprint, jamais
l'inverse.

## Le suffixe `.jinja`

Un fichier porte le suffixe `.jinja` seulement s'il contient une variable
(`{{ }}`) ou une condition (`{% %}`). Un fichier qui n'en a pas est copié tel
quel. Un test échoue sur un `.jinja` sans syntaxe Jinja.

Autres règles :

- Le suffixe ne se pose jamais sur un dossier.
- Un fichier qui a une variable et une syntaxe étrangère (`${{ }}` de GitHub
  Actions, `{{.VAR}}` de Taskfile, formats de `docker inspect`) met la
  syntaxe étrangère dans `{% raw %}`.
- Le fichier de réponses de Copier s'appelle
  `{{_copier_conf.answers_file}}.jinja`.

La règle complète est dans le tableau « Règles de gabarit » du contrat de
disposition (RS-02).

## Qui possède quel fichier

Deux listes, tenues par un seul fichier : [l'inventaire](saas-b2b-inventory.yaml)
classe chaque fichier du golden repo par couche, propriétaire et variable.

- Propriétaire `project` : le fichier est écrit une fois, puis il appartient à
  l'utilisateur (`src/`, `CODEOWNERS`, `security/scan-exceptions.yaml`, les
  valeurs de `gcp/k8s/values/`, `README.md`, `celian.spec.yaml`). La liste
  `_skip_if_exists` de `copier.yml` en est la copie.
- Propriétaire `blueprint` : `copier update` le tient à jour (`k8s/`,
  `policy/`, `tests/`, `Taskfile.yml`, `renovate.json`, workflows, `local/`,
  `gcp/`).
- Propriétaire `celian` : fichier de CELIAN, jamais rendu (`copier.yml`,
  l'inventaire, `tests/export/x01-standalone-copy.sh`).

Le tableau complet est dans « Ce qui reste au projet, ce que le blueprint
tient » du contrat de disposition. L'inventaire tient aussi, sous
`rendered_only`, les fichiers que le rendu a et que le golden repo n'a pas.
Un test classe chaque fichier du rendu complet dans l'une des deux listes.

## Ce qu'on ne met jamais dans le modèle

- Aucun `_tasks`, `_migrations` ni `_jinja_extensions` dans `copier.yml`, ni
  dans un gabarit : le blueprint n'exécute aucun code au rendu (ADR-002,
  condition 6). Un test l'impose.
- Aucun digest d'image dans un fichier `.jinja` (contrôle S23). Les digests
  vivent dans des fichiers non gabarits, que Renovate met à jour.
- Aucun secret, jamais (principe IX de la constitution).

## Décisions du 2026-12-02 qui touchent l'édition

Le détail est dans la section « Décisions du DSI du 2026-12-02 » de
[l'inventaire du golden repo](../specs/002-blueprint-spec-cli/golden-inventory.md).

| Décision | Ce que ça change pour qui édite |
| --- | --- |
| D1 | `project.repository` est obligatoire sous `gcp` ; `gcp/k8s/bootstrap/root-sync.yaml` est un gabarit du blueprint |
| D2 | Le nom du projet fait de 4 à 20 caractères sous `gcp`, 40 au plus ailleurs : un suffixe de plus de 23 caractères sur un nom d'objet Kubernetes dépasse 63 |
| D3 | `renovate.json`, `Taskfile.yml` et `.betterleaks.toml` restent au blueprint, une modification locale passe par la fusion de `copier update` |
| D4 | `security/scan-exceptions.yaml` est au projet, premier rendu avec la liste vide |
| D5 | Le README est scindé : `README.md` court au projet, `docs/blueprint.md` au blueprint |
| D6 | Les renvois à des ADR, specs et RS restent tels quels ; `docs/blueprint.md` dit qu'ils désignent les documents de CELIAN |
| D7 | `x01-standalone-copy.sh` appartient à CELIAN et n'est pas porté |
| D8 | Un fichier `only_profile` se rend seulement si `local` est visée et que le profil correspond |
| D12 | `gcp/envs/prod/terraform.tfvars.example` est un gabarit ; `name` et `app_namespace` valent le nom du projet (étape 10, à confirmer à l'intégration) |
| D13 | Les titres des diagrammes C4 sont des sections Markdown ; « GitHub » et « Google Cloud » restent des constantes de `c4.py` (étape 11, à confirmer à l'intégration) |
| D14 | Hôte public et registre des images sur GCP : deux risques pour la GATE 3 |
| D15 | Renovate suit le blueprint : les gestionnaires personnalisés de `renovate.json` (racine de CELIAN) visent `blueprints/saas-b2b/`, noms conditionnels et suffixe `.jinja` compris, et `ignorePaths` exclut `golden/**` |

D9 à D11 portent sur la CLI et non sur le blueprint : voir
`specs/002-blueprint-spec-cli/contracts/cli.md`.

### Renovate et le golden repo (D15)

Le Renovate de CELIAN lit `blueprints/saas-b2b/`, pas `golden/`. Une version
mise à jour par Renovate change donc le blueprint, et le golden repo devient
différent du rendu. Le job `golden-render` de la CI reste rouge sur cette PR
jusqu'à ce que quelqu'un lance, sur la branche de Renovate, le hook de
régénération et pousse le résultat :

```sh
pre-commit run golden-render --hook-stage manual
```

Les motifs de fichiers de `renovate.json` écrivent la condition de dossier
(`{% if 'local' in targets %}local{% endif %}`) avec ses accolades protégées, et
acceptent `.jinja` en fin de nom. La politique S23 (`renovate_rules.rego`)
exige ces motifs à la lettre quand `platform.yaml` se trouve sous
`blueprints/saas-b2b/`, et le script `scripts/renovate/check-renovate.sh` les
vérifie.

Un fichier `.jinja` peut couper un commentaire `# renovate:` de sa ligne de
valeur par une balise de gabarit : le gestionnaire ne verrait alors pas la
version. Le contrôle des commentaires tourne sur le golden repo, c'est-à-dire
sur le rendu, pas sur le gabarit.

## Limites connues

- La double maintenance (blueprint et golden repo) n'existe plus quand le rendu
  fait le golden repo, mais elle demande que la régénération soit lancée à
  chaque modification. Un test de dérive est à confirmer à l'intégration.
- Ce que devient une modification locale d'un fichier du blueprint après
  `copier update` n'est pas prouvé. L'épreuve de la mise à jour est en phase 4
  (R-11).
