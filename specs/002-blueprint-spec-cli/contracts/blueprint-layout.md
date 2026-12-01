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
| `profile` | `str` | `profile`, absent sans `local` |
| `gcp_project_id`, `gcp_region` | `str` | `gcp`, absents sans `gcp` |
| `kubernetes_minor`, `postgres_major`, `cache_engine_line` | `str` | valeurs de `platform.yaml` (data-model, « Valeurs partagées »), tenues par la CLI à partir du catalogue et du blueprint |
| `resolved` | `yaml` | l'option du catalogue retenue pour chaque brique et chaque cible (nom du service, mode) |
| `c4_context`, `c4_containers_local`, `c4_containers_gcp` | `str` | texte Mermaid de `contracts/c4-architecture.md` |

## Ce qui reste au projet, ce que le blueprint tient (RS-05, FR-013)

| Chemin du rendu | Propriétaire | `_skip_if_exists` |
| --- | --- | --- |
| `src/` (API, front, tests) | le projet : l'application d'exemple, que l'utilisateur remplace | oui |
| `.github/CODEOWNERS` | le projet | oui |
| `README.md` | à trancher par l'inventaire (T052) : mélange du texte du projet et de celui du blueprint | à trancher |
| `celian.spec.yaml` | le projet, écrit par la CLI (copie de la spec) | oui |
| `celian.lock.yaml` | le blueprint, écrit par la CLI : SHA du blueprint, options résolues ; dépend du commit, absent du golden repo | non |
| `k8s/`, `policy/`, `security/`, `tests/`, `Taskfile.yml`, `platform.yaml`, `renovate.json`, hooks, `.github/workflows/` | le blueprint | non |
| `local/`, `gcp/` | le blueprint | non |
| `docs/architecture.md` | le blueprint, régénéré à chaque génération | non |

Un test classe chaque fichier du rendu complet dans l'une des deux listes et échoue sur un fichier qui n'est dans aucune. L'épreuve de la mise à jour, qui dit si cette découpe tient (R-11), est en phase 4.

## Jobs et réglages du projet généré (FR-020)

Le rendu porte, dans `.github/workflows/`, les jobs sur kind du golden repo qui lui manquent (`e2e-lite`, `gcp-on-kind`), et un script de réglages du dépôt qui pose la relecture obligatoire des propriétaires, décrit en code comme celui de CELIAN et lancé par l'utilisateur avec ses droits. Les deux sont décidés par l'ADR de la phase (T099), avec la question de coût pour [FINOPS].

## Cibles absentes (FR-012)

Un rendu `local` seul n'a ni `gcp/`, ni tâche, ni job, ni ligne de README, ni composant de kustomize qui la nomme. Un rendu `gcp` seul n'a ni `local/`, ni rien qui le nomme. Un rendu à une seule cible n'a pas de test de parité (contrat de la spec 001). Les fichiers communs qui se branchent sur la cible (`Taskfile.yml`, `README.md`, `.github/workflows/*`, les compositions de `k8s/overlays/`) sont des fichiers `.jinja` : la liste de ces fichiers est la sortie de l'inventaire (T052) et la mesure de la dette de gabarit.
