# Contrat : disposition du blueprint `saas-b2b`

Ce contrat sert à celui qui écrit le blueprint (étapes 8 à 10) et à celui qui le teste. Il reprend [contracts/layers.md de la spec 001](../../001-golden-repo-saas-b2b/contracts/layers.md) et en fait des dossiers conditionnels. Les choix tiennent à l'essai de la tâche T009 ; s'il les contredit, l'ADR de la disposition (T011) corrige ce fichier.

## Racine du dépôt de CELIAN

```text
copier.yml                          modèle Copier : questions, _subdirectory, _skip_if_exists, rien d'exécutable
blueprints/saas-b2b/                racine du rendu (_subdirectory)
├── .copier-answers.yml.jinja       nommé {{_copier_conf.answers_file}}.jinja (docs/creating.md, v9.19.1)
├── docs/architecture.md.jinja      schéma C4 : texte Mermaid donné par la CLI
├── ... fichiers et dossiers de la couche commune, tels que dans golden/saas-b2b/
├── {% if 'local' in targets %}local{% endif %}/     couche local (dossier conditionnel, sans suffixe)
└── {% if 'gcp' in targets %}gcp{% endif %}/         couche gcp
```

Les dossiers `blueprints/saas-b2b/common`, `local` et `gcp` posés par la phase 0 sont retirés : aucune couche `common/` n'existe, la couche commune est la racine. Le `CLAUDE.md` décrit encore `saas-b2b/{common,local,gcp}` : le DSI le corrige (note de handoff du plan).

Le nom exact de la condition dans le nom de dossier se fixe à l'essai T009 : `copier.yml` n'accepte pas toute expression de nom, et Jinja de Copier rend les noms de chemin. Les noms avec accolades et espaces se testent sur macOS, Linux et en CI.

## Règles de gabarit (RS-02)

| Règle | Contrôle |
| --- | --- |
| Le suffixe `.jinja` ne se pose que sur un fichier qui porte une variable ou une condition | un test liste les fichiers `.jinja` sans `{{` ni `{%` et échoue |
| Le suffixe reste hors d'une condition de nom de fichier ; un dossier ne le porte jamais | l'essai T009, puis un test de noms |
| Un fichier qui cumule une variable et une syntaxe étrangère (`${{ }}`, `{{.VAR}}`) place l'étrangère dans `{% raw %}` | un test rend le fichier et compare à l'attendu |
| Un digest d'image n'est jamais dans un fichier `.jinja` (S23) | S23 du golden repo sur le rendu |
| Aucun `_tasks`, `_migrations`, `_jinja_extensions` | un test du `copier.yml` et de tout `*.jinja` (ADR-002, condition 6) |

## Questions de `copier.yml`

Toutes données par la CLI, aucune posée (RS-03). Noms proposés, finalisés par l'inventaire (T053) :

| Question | Type | Origine |
| --- | --- | --- |
| `project_name`, `project_description` | `str` | `project` |
| `owners` | `yaml` (liste) | `project.owners` |
| `targets` | `yaml` (liste) | `targets` |
| `profile` | `str` | `profile`, absent sans `local` (défaut vide) |
| `gcp_project_id`, `gcp_region` | `str` | `gcp`, absents sans `gcp` (défaut vide) |
| `repository` | `str` | `project.repository`, obligatoire sous `gcp` (D1 du 2026-12-02), absent sinon (défaut vide) |
| `resolved` | `yaml` | l'option du catalogue retenue pour chaque brique et chaque cible (nom du service, mode) |
| `open_fields` | `yaml` | `Resolution.open_fields` : les champs ouverts, pour le `README.md` du projet (défaut liste vide) |
| `c4_context`, `c4_containers_local`, `c4_containers_gcp` | `str` | texte Mermaid de `contracts/c4-architecture.md` (défaut vide) |

`kubernetes_minor`, `postgres_major` et `cache_engine_line` ne sont pas des questions : ce sont des constantes du blueprint que Renovate met à jour avec leurs digests (RS-02, [inventaire](../golden-inventory.md), section « Les valeurs de `platform.yaml` restent des constantes »). La CLI donne encore `postgres_major` et `cache_engine_line` comme données, que le blueprint ne lit pas : écart E8-3.

## Ce qui reste au projet, ce que le blueprint tient (RS-05, FR-013)

| Chemin du rendu | Propriétaire | `_skip_if_exists` |
| --- | --- | --- |
| `src/` (API, front, tests) | le projet : l'application d'exemple, que l'utilisateur remplace | oui |
| `.github/CODEOWNERS` | le projet | oui |
| `README.md` | le projet : fichier court (nom, description de la spec, démarrage, « À faire avant le premier apply » avec `open_fields`, lien vers `docs/blueprint.md`), D5 du 2026-12-02 | oui, motif `/README.md` |
| `docs/blueprint.md` | le blueprint : le texte du README du golden, plus la liste `open_fields` ; une ligne dit que les renvois à des ADR, specs et RS désignent les documents de CELIAN (D6) | non |
| `celian.spec.yaml` | le projet, écrit par la CLI (copie de la spec) | oui, motif `/celian.spec.yaml` |
| `celian.lock.yaml` | le blueprint, écrit par la CLI : SHA du blueprint, options résolues ; dépend du commit, absent du golden repo | non |
| `security/scan-exceptions.yaml`, `gcp/k8s/values/` | le projet : décisions et valeurs que l'équipe écrit (D4 : premier rendu avec la liste vide) | oui |
| `k8s/`, `policy/`, `security/` hors exceptions, `tests/`, `Taskfile.yml`, `platform.yaml`, `renovate.json`, `.betterleaks.toml`, hooks, `.github/workflows/` | le blueprint (D3 : une modification locale de `renovate.json`, de `Taskfile.yml` ou de `.betterleaks.toml` passe par la fusion de `copier update`, voir E8-5) | non |
| `local/`, `gcp/` (dont `gcp/k8s/bootstrap/root-sync.yaml`, rendu depuis `project.repository`, D1) | le blueprint | non |
| `docs/architecture.md` | le blueprint, régénéré à chaque génération | non |
| `copier.yml`, `blueprints/saas-b2b-inventory.yaml`, `tests/golden/x01-standalone-copy.sh` | `celian` : fichiers de CELIAN, jamais rendus, ni gabarits, ni variables. `x01` a quitté `golden/saas-b2b/tests/export/` à l'étape 12 (D7 du 2026-12-02) : il copie le golden hors de CELIAN, donc il vit à la racine de CELIAN et l'inventaire, qui ne liste que le golden, ne le contient plus | sans objet |

L'inventaire est la source des deux listes : `blueprints/saas-b2b-inventory.yaml` classe chaque fichier du golden (`owner`) et liste sous `rendered_only` les fichiers qu'un rendu a et que le golden n'a pas. `_skip_if_exists` de `copier.yml` en est la liste « projet », un fichier de racine précédé d'une barre oblique (syntaxe de gitignore : sans elle, `README.md` attraperait `gcp/README.md`). Un test (T066) classe chaque fichier du rendu complet dans l'une des deux listes, échoue sur un fichier qui n'est dans aucune, et vérifie qu'un fichier est sauté exactement quand le projet le possède. L'épreuve de la mise à jour, qui dit si cette découpe tient (R-11), est en phase 4.

## Jobs et réglages du projet généré (FR-020)

Le rendu porte, dans `.github/workflows/`, les jobs sur kind du golden repo qui lui manquent (`e2e-lite`, `gcp-on-kind`), et un script de réglages du dépôt qui pose la relecture obligatoire des propriétaires, décrit en code comme celui de CELIAN et lancé par l'utilisateur avec ses droits. Les deux sont décidés par l'ADR de la phase (T099), avec la question de coût pour [FINOPS].

## Cibles absentes (FR-012)

Un fichier marqué `only_profile` dans l'inventaire se rend seulement si la cible `local` est visée et que le profil correspond (D8 du 2026-12-02) : un rendu `gcp` seul n'en rend aucun, un rendu `lite` n'en rend aucun de `standard`.

Un rendu `local` seul n'a ni `gcp/`, ni tâche, ni job, ni ligne de README, ni composant de kustomize qui la nomme. Un rendu `gcp` seul n'a ni `local/`, ni rien qui le nomme. Un rendu à une seule cible n'a pas de test de parité (contrat de la spec 001). Les fichiers communs qui se branchent sur la cible (`Taskfile.yml`, `README.md`, `.github/workflows/*`, les compositions de `k8s/overlays/`) sont des fichiers `.jinja` : la liste de ces fichiers est la sortie de l'inventaire (T052) et la mesure de la dette de gabarit.
