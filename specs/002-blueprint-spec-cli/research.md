# Research : blueprint SaaS B2B, spec projet v1 et CLI

Écrit par [ARCHI] le 2026-12-01, pour `plan.md`. Chaque point donne la décision, sa raison, les options écartées et, quand un fait technique est repris, sa source et sa date de lecture (principe VIII). Les recherches des agents du 2026-12-01 (`CELIAN-recherche/2026-12-01/`) servent de piste : tout fait qui entre ici a été relu à sa source, ou il est marqué « non vérifié » avec le point qui le lèvera. Les essais d'exécution (Copier, validation) ne se lancent pas à la main : ils sont des tâches de test, lancées par `pre-commit` et par la CI (consigne du `CLAUDE.md`).

## RS-01 Disposition et publication du blueprint

**Décision.** Un seul modèle Copier. Un `copier.yml` à la racine du dépôt de CELIAN, avec `_subdirectory: blueprints/saas-b2b`. Le contenu de ce sous-dossier reprend l'arbre du golden repo : la couche commune à la racine, `local/` et `gcp/` en dossiers dont le nom est une condition Jinja. Les dossiers `blueprints/saas-b2b/{common,local,gcp}` que le `CLAUDE.md` décrit disparaissent : Copier n'a qu'une racine de modèle, donc trois modèles côte à côte ne s'y rendent pas.

**Faits relus.**

- `_subdirectory` : « Subdirectory to use as the template root when generating a project. If not specified, the root of the template is used. » (<https://github.com/copier-org/copier/blob/v9.19.1/docs/configuring.md>, lu par `gh api` le 2026-12-01).
- Le code lit `_subdirectory` dans le `copier.yml` de la racine du clone, et ne connaît aucune adresse avec sous-chemin : `copier/_main.py` (`template_copy_root`) et `copier/_template.py` (`subdirectory`, `config_data`), tag v9.19.1, lus le 2026-12-01.
- Avec un `_subdirectory` qui désigne un vrai dossier, le défaut de `_exclude` devient `[]` (même page).
- Un nom de fichier ou de dossier peut être une condition : `{% if ci == 'github' %}.github{% endif %}` pour un dossier, `{% if use_precommit %}.pre-commit-config.yaml{% endif %}.jinja` pour un fichier. Le suffixe doit rester hors de la condition, et un dossier ne porte jamais le suffixe (docs, section « Conditional files and directories », lue le 2026-12-01).
- Un nom qui se rend vide est omis : le rendu des chemins saute toute partie rendue comme chaîne vide (`copier/_main.py`, `_render_parts`, tag v9.19.1, lu le 2026-12-01). La recherche du matin le notait « non trouvé » dans les docs, le code le dit.
- La recommandation de Copier est « 1 template = 1 Git repository » : l'information de version vient des étiquettes Git, partagées par tout le dépôt (docs, section `subdirectory`, lue le 2026-12-01).

**Raison.** Le MVP n'a qu'un blueprint, donc l'avertissement de Copier ne mord pas encore. Un second dépôt public coûterait un dépôt de plus à protéger, à versionner et à faire relire par [SECU], pour rien aujourd'hui. Les étiquettes du dépôt de CELIAN sont celles de release-please : la version du blueprint est celle du générateur.

**Écarté.** Un dépôt séparé pour le blueprint : repli seulement si l'essai de la tâche T009 échoue. Trois modèles à la racine, `common`, `local` et `gcp` : impossible avec une racine unique.

**Risque pour après le MVP.** Un second blueprint (data, IoT) dans le même dépôt irait contre la recommandation de Copier. Il se règle quand il se présente, par un dépôt par blueprint. À noter dans l'ADR de la disposition, pas à traiter ici.

**À vérifier par essai (T009).** `copier.yml` à la racine avec `_subdirectory` rend le sous-dossier sans exposer `docs/`, `specs/` ni `golden/` ; les dossiers conditionnels disparaissent pour une cible absente ; le rendu d'un dossier conditionnel se compare à `diff -r`.

## RS-02 Gabarits et collisions de syntaxe

**Décision.** Le suffixe `.jinja` (défaut de Copier) ne se pose que sur les fichiers qui portent une variable ou une condition. Les autres sont copiés tels quels. Les workflows GitHub (`${{ }}`), les Taskfiles (`{{ }}` de Go) et les fichiers que Renovate surveille restent donc intacts, sauf s'ils ont une variable de projet, auquel cas le bloc de syntaxe étrangère passe dans `{% raw %}`.

**Faits relus.** Le suffixe par défaut est `.jinja`. Un fichier sans le suffixe est copié sans être rendu quand le suffixe n'est pas vide. Un fichier avec le suffixe voisin d'un fichier sans lui masque l'autre (docs, section `templates_suffix`, lue le 2026-12-01). Avec un suffixe non vide, une erreur de lecture comme gabarit arrête Copier (même section).

**Raison.** C'est le comportement documenté, et il garde le golden repo lisible : un fichier sans variable est le même dans le blueprint et dans le rendu. Un compteur du nombre de fichiers `.jinja` sert de mesure de la dette de gabarit.

**Écarté.** Des délimiteurs Jinja personnalisés par `_envops` : la doc n'en donne qu'un exemple, pour Copier 5 (lu le 2026-12-01), et chaque fichier du golden repo aurait à vivre avec eux. Suffixe vide : rendrait tous les fichiers, donc ceux de la CI.

**Piège connu.** Un digest d'image dans un fichier `.jinja` casserait les contrôles Renovate du golden repo (S23). Les digests restent dans des fichiers non gabarits. L'inventaire (T052) liste tout fichier qui cumule digest et variable et propose, pour chacun, l'extraction de la variable dans un fichier voisin.

## RS-03 Les données passent par des questions

**Décision.** Chaque variable du blueprint est déclarée comme question dans `copier.yml`, jamais posée : la CLI les donne toutes par `data` et lance Copier sans interaction. Les structures (liste de propriétaires, options résolues) passent en question de type `yaml` ou `json`.

**Fait relu.** `data` : « Give answers to questions through CLI/API », et ne se définit pas dans `copier.yml`, « where its equivalent would be just normal questions with default answers » (docs, section `data`, lue le 2026-12-01). Le fichier `--data-file` est une option de la ligne de commande de Copier ; la CLI de CELIAN appelle l'API (`run_copy`, ADR-002) et donne un dictionnaire.

**Non vérifié.** Que `run_copy(data=...)` accepte un dictionnaire imbriqué pour une question de type `yaml`, et ce qu'il fait d'une clé de `data` qui n'est pas une question. Tâche T009.

## RS-04 Le fichier de réponses et `_commit`

**Fait relu.** `_commit` n'est pas le SHA demandé : c'est la sortie de `git describe --tags --always` du clone du modèle (`copier/_template.py`, propriétés `commit` et `metadata`, tag v9.19.1, lu le 2026-12-01). Sans étiquette, c'est un SHA abrégé ; avec une étiquette, `<étiquette>-<n>-g<sha abrégé>`. Le même fichier expose `commit_hash` (`git rev-parse HEAD`). Le fichier de réponses s'écrit par un modèle nommé `{{_copier_conf.answers_file}}.jinja`, dont le contenu est `{{ _copier_answers|to_nice_yaml -}}` (`docs/creating.md`, tag v9.19.1, lu par `gh api` le 2026-12-01) ; le chemin par défaut est `.copier-answers.yml` (`configuring.md`, section `answers_file`, même date).

**Décision.** La génération passe à Copier un `vcs_ref` qui est un SHA complet (ADR-002, condition 3), et le test de la tâche T010 relève ce que `_commit` contient ensuite. Si `_commit` n'est pas le SHA, la CLI ne s'en sert pas pour sa propre traçabilité : elle écrit le SHA demandé dans un champ à elle, du fichier de spec du projet (ENF-06). Le contrôle de `_commit` avant une mise à jour (ADR-002, condition 4) est de la phase 4.

**Raison.** Le déterminisme (US-004) compare deux rendus du même SHA : `_commit` est identique des deux côtés. Ce qui reste ouvert est la mise à jour, qui n'est pas dans cette phase.

**Pour le `diff -r` du golden repo.** `.copier-answers.yml` change à chaque commit du blueprint (`_commit`) et nomme un chemin local (`_src_path`). Il est exclu de la comparaison et n'est pas versionné dans `golden/saas-b2b/`, comme `celian.lock.yaml` que la CLI écrit avec le SHA du blueprint (H15). Un test à part vérifie son existence, ses clés et que `_src_path` désigne un blueprint de CELIAN.

## RS-05 Ce qui reste au projet après la première génération

**Fait relu.** `_skip_if_exists` : les motifs de fichiers qui ne sont écrits que s'ils n'existent pas, mais qui sont toujours présents ; ils se recréent à une mise à jour s'ils manquent (docs, section `skip_if_exists`, lue le 2026-12-01). Différence avec `_exclude` : un fichier exclu n'est jamais rendu pendant une mise à jour (même source).

**Décision.** Deux listes écrites dans `contracts/blueprint-layout.md`. Le projet garde : `src/` (code de l'application d'exemple, que l'utilisateur remplace par son métier), les tests de `src/`, `CODEOWNERS`, `README.md` après la première génération. Le blueprint tient à jour : `k8s/`, `local/`, `gcp/`, `policy/`, `security/`, `tests/`, `Taskfile.yml`, `.github/`, `renovate.json`, les hooks. `_skip_if_exists` reçoit la première liste. Un test échoue si un fichier du rendu n'est classé dans aucune. L'épreuve de la mise à jour est en phase 4 (R-11).

**Relecture du 2026-12-02 (D3, étape 8).** La page « Updating a project » de Copier 9.19.1 (<https://copier.readthedocs.io/en/v9.19.1/updating/>, lue le 2026-12-02) dit que Copier fusionne les changements du modèle dans le fichier que le projet a modifié, que les conflits sortent en marqueurs `inline` par défaut ou en fichiers `.rej` avec `--conflict rej`, et qu'il faut les relire à la main avant de valider. Elle dit aussi que les chemins de `skip_if_exists` voient leur présence assurée, sans dire si un fichier modifié y est laissé tel quel. RS-05 ne prouve donc pas ce que devient une modification locale de `renovate.json`, de `Taskfile.yml` ou de `.betterleaks.toml` : la fusion est documentée, son résultat sur ce blueprint ne l'est pas. L'épreuve reste celle de R-11, en phase 4.

**Réserve.** Le `README.md` mélange du texte du projet et du texte du blueprint (carte des couches, prérequis). La classification du README est une question de l'inventaire (T052), pas tranchée ici.

## RS-06 Le validateur de schéma

**Faits relus le 2026-12-01.** python-jsonschema : dernière release v4.26.0, publiée le 2026-01-07T13:41:11Z, licence MIT (API de GitHub), prise en charge « Full support for Draft 2020-12 » (README du dépôt, par la recherche du matin). Le validateur de 2020-12 est `Draft202012Validator`, et `format` n'est une assertion qu'avec un `format_checker` (ADR-009, sources, pages de python-jsonschema et de JSON Schema lues le 2026-11-19).

**Décision.** La CLI valide avec `Draft202012Validator`, un `format_checker` pour `date`, et `iter_errors` pour rapporter tout en une passe. Le schéma de la spec, comme celui du catalogue, pose `$schema` sur 2020-12, `additionalProperties: false` partout, un `pattern` et une `maxLength` sur chaque chaîne.

**Point à lever (ADR-009, « Négatives »).** `$` du module `re` de Python accepte aussi la position juste avant un saut de ligne final, alors qu'un motif JSON Schema suit ECMA 262. Si python-jsonschema évalue `pattern` avec `re.search`, une chaîne qui finit par un saut de ligne passe un motif en `$`. Non vérifié pour cette phase. Tâche T015 : un test le prouve ou le réfute ; en attendant, le chargeur strict refuse toute chaîne qui finit par un saut de ligne, comme le contrôle du catalogue.

**Surveillance.** R-24 : revérification de python-jsonschema le 2027-01-07 ; sans nouvelle release, le validateur tombe sous le critère. Alternative la plus crédible relevée le 2026-12-01 : jsonschema-rs, MIT, 2020-12 déclaré, release du jour. Aucun essai de conformité n'a été lu (Bowtie).

**Résultat de T015 (2026-12-01).** Prouvé : python-jsonschema 4.26.0 évalue `pattern` par `re.search` (`jsonschema/_keywords.py`, fonction `pattern`, lue dans l'environnement du hook `cli-tests`), et le test `tests/spec/test_pattern_newline.py` constate qu'une chaîne `abc\n` passe le motif `^[a-z]+$`, alors que `abc` suivi d'une espace et `abc\n\n` échouent. La lecture ECMA 262 est donc réfutée pour ce validateur. Un motif qui se termine par `(?![\s\S])` à la place de `$` refuse le saut de ligne final (même test). Conséquence : le schéma de la spec garde `$` (contrat), et le refus d'un saut de ligne final reste dans le chargeur strict et dans les règles de `celian validate` (T022, T024, T026). Le test garde son rôle : si une mise à jour de python-jsonschema change la réponse, il échoue.

## RS-07 Le chargeur YAML

**Décision.** `yaml.safe_load` après une passe structurelle sur l'arbre de nœuds, comme `scripts/catalog/catalog_yaml.py` : clés en double, alias, clés de fusion refusés, chaîne qui finit par un saut de ligne refusée, taille du fichier bornée, UTF-8 exigé. Un module de la CLI le reprend. La reprise duplique la logique du catalogue : l'écart est noté (E4-1), et un test rejoue le corpus de refus du catalogue sur le chargeur de la CLI, pour que les deux ne divergent pas en silence.

**Faits relus.** PyYAML ne détecte pas les clés en double et convertit une date sans guillemets en `datetime.date`, y compris par `safe_load` (ADR-009, section 1, sources lues le 2026-11-19, revérifiées au `constructor.py` de PyYAML par cet ADR). PyYAML exige 5.4 au moins (ADR-001, condition 1). Dernière étiquette de PyYAML sur GitHub : 6.0.4, du 2026-11-20 (API de GitHub, lue le 2026-12-01) ; sa publication sur PyPI et son âge de 7 jours se vérifient à la tâche T002, avant tout figement.

## RS-08 Le schéma C4 en Mermaid

**Faits relus le 2026-12-01.**

- GitHub rend les diagrammes Mermaid « in Markdown files », par un bloc de code `mermaid` ; la page ne nomme pas la version de Mermaid, demande de la vérifier (« check the Mermaid version currently in use »), et ne parle pas du type C4 (<https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams>).
- Mermaid décrit les diagrammes de contexte (`C4Context`), de conteneurs (`C4Container`), de composants, dynamique et de déploiement, « compatible with plantUML » ; la mise en page n'est pas automatique, l'ordre des instructions la règle ; le style est fixe (<https://mermaid.js.org/syntax/c4.html>, et son source `packages/mermaid/src/docs/syntax/c4.md` lu par l'API de GitHub). La dernière release publiée de Mermaid est `@mermaid-js/tiny@12.4.1`, du 2026-12-01, ce qui ne dit rien de la version de GitHub.

**Décision.** Le diagramme est écrit en `C4Context` et `C4Container`. Un module Python pur construit le texte depuis la spec résolue, sans modèle de langage ; le modèle Copier insère le texte dans `docs/architecture.md`. Raison de la génération par Python : la logique (cibles, modes, service par option) se teste en tests unitaires, et le modèle reste un gabarit sans branche de logique. Contrepartie : un `copier update` à la main, hors de la CLI, ne régénère pas les diagrammes (H12).

**Test.** La structure se teste en CI : mots-clés connus, identifiants déclarés avant d'être reliés, aucun identifiant en double, aucune relation vers un élément absent, aucun nom hors du catalogue. Le rendu se teste à la main par Lucas, sur GitHub : la CI ne le prouve pas. Repli si GitHub n'affiche pas C4 : un `flowchart` de même contenu, sous les conventions de C4.

**Écarté.** Structurizr ou PlantUML : un outil de plus à figer, et GitHub ne les rend pas. Un SVG généré : binaire à versionner, non diffable.

**Revérification du 2026-12-02 (T085, `cli/src/celian/c4.py`).** Source : <https://mermaid.js.org/syntax/c4.html>, lue le 2026-12-02 par résumé de la page, non relue mot à mot. Confirmé : les formes d'appel de `Person`, `System`, `System_Ext`, `Container`, `ContainerDb`, `Container_Ext`, `ContainerDb_Ext`, `Container_Boundary` et `Rel`, avec `Container_Boundary(alias, "libellé") {` fermé par `}`. Le paramètre technologie d'un conteneur est optionnel. `title` n'apparaît que dans les exemples, sans forme définie : le module ne l'emploie pas (E11-2). Les mots-clés employés sont tous dans la liste permise ci-dessus.

## RS-09 Paquet, Python et verrou

**Décision.** Un paquet standard (`pyproject.toml`, disposition `src/`), sans import ni appel d'uv (ADR-003, condition 1). Version minimale de Python : 3.12, valeur proposée par l'ADR-003 (condition 2). Dépendances directes : Copier (9.19.1, plafond `<10`), Jinja2 (3.1.6 au moins), PyYAML (5.4 au moins), python-jsonschema (4.26.0). Un verrou avec empreintes fige l'arbre complet, installé en CI par `uv pip install --require-hashes` (le paquet ne le lance pas : uv reste hors de `cli/src/`).

**Raison.** Le verrou fige l'arbre pour la CI et pour le poste, et ne rend pas uv obligatoire à l'exécution.

### Vérifié le 2026-12-01 par [DEV] (T001 à T003)

**Python, plancher 3.12 confirmé (T001).**

- Fins de support, <https://devguide.python.org/versions/>, lu le 2026-12-01 : 3.10 en fin de vie depuis le 2026-10-01 ; 3.11, fin en 2027-10 ; 3.12, sortie le 2023-10-02, fin en 2028-10 ; 3.13, fin en 2029-10 ; 3.14, fin en 2030-10 ; 3.15, sortie le 2026-10-09, fin en 2031-10. La page précise que les dates en italique sont planifiées et peuvent bouger.
- Runner GitHub Ubuntu 24.04, image 20261122.23.1 : Python 3.11.18, 3.12.16, 3.13.18, 3.14.10 et 3.15.2 (`images/ubuntu/Ubuntu2404-Readme.md` du dépôt actions/runner-images, lu par `gh api` le 2026-12-01). La liste de l'ADR-003 (3.11 à 3.15.2) tient. Le même fichier annonce que le label `ubuntu-latest` passera sur Ubuntu 26.04 en novembre 2026 (issue 14748) : `ci.yml` épingle déjà Python par `UV_PYTHON`, donc le changement ne touche pas le job `cli`, mais il se relit à la prochaine mise à jour des runners.
- Distributions : Ubuntu 24.04 (noble) livre python3 3.12.3 (<https://packages.ubuntu.com/noble/python3>, lu le 2026-12-01) ; Debian stable (trixie) livre 3.13.5 (<https://packages.debian.org/stable/python3>, lu le 2026-12-01). Fedora et Arch : non vérifiés.
- macOS : aucune source d'Apple lue. Observation locale du 2026-12-01 : `/usr/bin/python3 -V` répond 3.9.6, sous le plancher. Un Mac a donc besoin d'un Python 3.12 au moins par Homebrew, python.org ou uv ; c'est un prérequis de la documentation d'installation (phase 5, ADR-003), et `celian` sort en code 2 sous le plancher (FR-017).
- Les cinq dépendances directes déclarent `requires_python >= 3.10` sur PyPI (lu le 2026-12-01) : le plancher 3.12 ne les gêne pas.

**Décision : 3.12 au moins.** Il couvre Ubuntu 24.04 et Debian stable, laisse 3.11 de côté malgré son support jusqu'en 2027-10 (le plancher monterait en 2027 sinon), et correspond à la version que `ci.yml` épingle déjà.

**Dépendances directes (T002).** Métadonnées JSON de PyPI, `https://pypi.org/pypi/<paquet>/<version>/json`, lues le 2026-12-01.

| Paquet | Version | Publiée | Âge au 2026-12-01 | Licence |
| --- | --- | --- | --- | --- |
| copier | 9.19.1 | 2026-10-13 | 49 jours | MIT |
| jinja2 | 3.1.6 | 2025-03-05 | plus d'un an | BSD-3-Clause (champ vide sur PyPI ; `gh api repos/pallets/jinja`) |
| pyyaml | 6.0.4 | 2026-11-20 | 11 jours | MIT |
| jsonschema | 4.26.0 | 2026-01-07 | 328 jours | MIT |
| pytest | 9.2.0 | 2026-10-27 | 35 jours | MIT |

Copier 9.19.1 exige jinja2 >= 3.1.6, pyyaml >= 5.3.1, pydantic >= 2.4.2, plumbum, questionary, pathspec, platformdirs, packaging, pygments, colorama, dunamai, funcy et jinja2-ansible-filters (même source). Bornes retenues dans `cli/pyproject.toml` : `copier >= 9.19.1, < 10` (ADR-002, condition 2), `jinja2 >= 3.1.6`, `pyyaml >= 5.4` (ADR-001, condition 1), `jsonschema >= 4.26.0`, et `pytest == 9.2.0` dans l'extra `test`. PyYAML 6.0.4 a 11 jours, plus que les 7 du principe VI. Le build-system demande `setuptools >= 77.0.3` (borne basse du guide <https://packaging.python.org/en/latest/guides/writing-pyproject-toml/>, lu le 2026-12-01) ; setuptools écrit les expressions SPDX dans `project.license` depuis la 77.0.0 (<https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html>, lu le 2026-12-01). La borne basse suffit : le build-system n'est pas figé par le verrou, et ni pip ni uv ne vérifient d'empreinte sur les dépendances de construction (limite relevée, voir E1-3).

Les versions transitives du verrou sont celles que le résolveur retient avec `UV_EXCLUDE_NEWER=2026-11-24T00:00:00Z`, soit aucun fichier publié depuis moins de 7 jours au 2026-12-01 ; la licence de chacune n'a pas été relue une à une (E1-2).

**Outil du verrou à empreintes (T003).** Décision de [DEV], relecture [SECU] attendue (T108).

- `uv pip compile`, qui écrit un fichier au format requirements avec `--generate-hashes`. Options lues dans `uv pip compile --help` d'uv 0.12.23 (Homebrew, 2026-10-03), le 2026-12-01 : `--generate-hashes` « Include distribution hashes in the output file » ; `--universal` « single requirements.txt output file that is compatible with all operating systems, architectures, and Python implementations » ; `--only-binary` « Only use pre-built wheels; don't build source distributions » ; `--python-version` ; `--exclude-newer`, avec la variable `UV_EXCLUDE_NEWER`. La page de référence en ligne était trop longue pour être relue en entier : l'aide du binaire fait foi.
- Installation en CI : `uv pip install --require-hashes -r cli/requirements.lock` (<https://docs.astral.sh/uv/pip/compile/>, lu le 2026-12-01 : « To check runtime dependencies with `uv pip install` or `uv pip sync`, use `--require-hashes` »). La CI n'utilise pas pip. Pour qui n'a pas uv, `pip install --require-hashes -r cli/requirements.lock` donne la même garantie : pip exige alors un `==` et des empreintes pour chaque exigence, dépendances comprises (<https://pip.pypa.io/en/stable/topics/secure-installs/>, lu le 2026-12-01).
- Le fichier est du texte lisible par pip : uv le régénère et l'installe en CI, jamais dans le code du paquet : pas d'import ni d'appel d'uv dans `cli/src/` (ADR-003, condition 1). Sans uv, `pip-compile` de pip-tools produit le même format ; non évalué ici.
- Renovate : le gestionnaire `pip-compile` accepte `uv pip compile`, lit la commande dans l'en-tête du fichier (donc pas de `--no-header`), exige un `managerFilePatterns` explicite, et prend `pyproject.toml` comme source par le gestionnaire `pep621` (<https://docs.renovatebot.com/modules/manager/pip-compile/> et <https://docs.renovatebot.com/modules/manager/pep621/>, lues le 2026-12-01). La date limite ne passe donc pas dans la commande : `UV_EXCLUDE_NEWER` se pose à la génération, sinon l'en-tête figerait la date.
- Clés de `renovate.json` posées par T008, lues le 2026-12-01 dans `docs/usage/configuration-options.md` du dépôt renovatebot/renovate (dernière release 45.11.1, publiée le 2026-12-01, lue par `gh api`) : `rangeStrategy` « `replace` = Replace the range with a newer one if the new version falls outside it, and update nothing otherwise », utilisable dans une règle `packageRules` ; `groupName` et `allowedVersions` existent aussi, mais la politique S23 du golden repo les refuse hors de sa liste (E1-4).
- Commande de génération, lancée depuis la racine du dépôt : `UV_EXCLUDE_NEWER=2026-11-24T00:00:00Z uv pip compile cli/pyproject.toml --extra test --generate-hashes --universal --python-version 3.12 --only-binary :all: -o cli/requirements.lock`.

**Non vérifié, à lever.** Fedora et Arch ; la licence des dépendances transitives ; une source d'Apple pour le Python de macOS ; le comportement de Renovate quand il régénère le verrou (il relit l'en-tête sans `UV_EXCLUDE_NEWER`, donc la règle des 7 jours repose alors sur son propre `minimumReleaseAge`).

## RS-10 Évolution du schéma d'entrée du catalogue

**Décision.** Le schéma d'entrée passe en `schema_version: 2`, parce que les ajouts changent les formes admises : le type de cible `absent` (ADR-014), l'attribut `companions` d'une cible `oss` (ADR-011), la valeur `individual` de `governance.model` (ADR-014), les standards `jwt`, `openid-connect` et `smtp` (ADR-013, ADR-014),, un champ qui dit quelle valeur abstraite de la spec une entrée sert (`abstract_value`, voir ci-dessous), et `blocking` sur chaque champ ouvert (`pending`) : la résolution refuse une option qui en porte un bloquant et liste les autres en avertissement (H14, décision à confirmer par Lucas dans l'ADR-022). Les entrées en version 1 restent valides tant qu'aucun champ nouveau n'est requis ; les deux entrées déclarées par la spec (`gateway`, `secrets`) sont migrées.

**Le champ `abstract_value`.** Le fichier d'une brique porte le nom de la brique (`database`), la spec porte le type (`postgres`). Rien ne relie les deux aujourd'hui. Une entrée déclarée par la spec nomme donc la valeur qu'elle sert, et la résolution refuse une valeur que l'entrée ne sert pas. Une entrée déclarée par la cible n'en porte pas.

**Standards à sourcer (principe VIII).** `jwt`, `openid-connect` et `smtp` entrent dans le tableau de `catalog/README.md` avec une source officielle lue le jour de la PR. Les ADR citent des pistes (RFC 5321 pour `smtp`, lue le 2026-11-24) ; la tâche T030 relit chaque source. Sources relues le 2026-12-01 et inscrites dans `catalog/README.md` : RFC 7519 (<https://www.rfc-editor.org/info/rfc7519>), RFC 5321 (<https://www.rfc-editor.org/info/rfc5321>), OpenID Connect Core 1.0 (<https://openid.net/specs/openid-connect-core-1_0.html>).

**Écarté.** Garder la version 1 en ajoutant des champs facultatifs : `absent` change la règle « `gcp` est managé, ou libre avec raison », qui est une forme et non un champ. Faire porter la valeur abstraite par le nom du fichier : `postgres.yaml` contredit `declared_by` et l'exemple de l'ADR-009 (`<id>` est le nom de la brique).

## RS-11 Charge de relecture du catalogue

L'ADR-009 renvoie à la phase 3 la mesure. Elle se calcule, pas à l'estime : pour chaque entrée, la date d'expiration (six mois après `verified_on` et après chaque `read_on`), puis le nombre de relectures sur douze mois, et le temps d'une relecture mesuré sur une entrée relue en conditions réelles (T041). Le script de contrôle a déjà ces dates ; la tâche ajoute une sortie de liste triée, sans changer ses règles.

## RS-12 Le golden repo et la génération

**Décision.** La spec d'exemple vit dans `schema/examples/valid/golden.yaml`. La génération depuis elle dans un dossier neuf donne un arbre que la CI compare à `golden/saas-b2b/`. La comparaison exclut `.copier-answers.yml` et `celian.lock.yaml`. Les variables que l'inventaire (T052) liste sont normalisées avant la comparaison, ou le golden repo les porte à leur valeur d'exemple : le nom du projet du golden repo est celui de la spec d'exemple, donc la comparaison ne les masque pas, elle les rend identiques.

**Raison.** Faire de la spec d'exemple la spec du golden repo supprime la normalisation : le rendu est le golden repo, octet pour octet. Seule la liste de ce qui change quand le nom change est testée par la seconde spec (FR-012).

**Conséquence sur les noms.** Le nom du projet du golden repo reste `saas-b2b` (c'est lui qui apparaît dans les fichiers aujourd'hui). La spec d'exemple le porte. La seconde spec, au nom différent, sert au test de FR-012.

## RS-13 Combinaisons de la génération croisée

Cinq combinaisons : `local` avec `lite`, `local` avec `standard`, `local` et `gcp` avec `lite`, `local` et `gcp` avec `standard`, `gcp` seule (H8). Chacune passe le rendu, les tests de chemins (S06 du golden repo) et, pour la combinaison complète en `standard`, les jobs sans cloud du golden repo (H4). Les jobs sur kind restent dans la CI de CELIAN, qui en a la capacité ; le projet généré gagne ses propres jobs sur kind (FR-020).

**Estimation de coût.** Le rendu d'une combinaison est court (ADR-002 : 0,48 s sur un gabarit de quatre fichiers, valeur non extrapolable à 718 fichiers, H13). Les jobs sur kind existent déjà dans la CI de CELIAN. Le seul coût nouveau est un job de matrice de cinq entrées sans cluster.

## RS-14 Ce que les écarts 220 et 221 demandent

- Écart 220 (spec 001) : la relecture obligatoire des propriétaires du code est un réglage du dépôt généré, que `scripts/github/apply-settings.sh` ne couvre pas. Décision proposée : le projet généré reçoit un script de réglages, sur le modèle de celui de CELIAN, que l'utilisateur lance avec ses droits ; le README le dit. L'ADR de la phase le tranche ; l'alternative est un texte seul.
- Écart 221 (spec 001) : le projet généré n'a aucun job sur kind. Décision proposée : un job `e2e-lite` et `gcp-on-kind` dans les workflows du projet généré, au sens de ceux de CELIAN, sur un runner GitHub, ce qui consomme des minutes d'un dépôt qui peut être privé (R-16). Question à [FINOPS] dans l'ADR.

## RS-15 Identifiant GCP, région et propriétaires du code

Relevé le 2026-12-01 par [DEV] (T013). Les `pattern` de `contracts/spec-v1.md` en découlent. Chaque ligne dit si la règle est écrite par la source ou déduite.

**Identifiant de projet GCP.** Source : <https://docs.cloud.google.com/resource-manager/docs/creating-managing-projects>, lue le 2026-12-01 (l'ancienne adresse `cloud.google.com` redirige vers celle-ci). Règles citées : « It must be 6 to 30 characters in length. », « It can only contain lowercase letters, numbers, and hyphens. », « It must start with a letter. », « It cannot end with a hyphen. », « It cannot be in use or previously used; this includes deleted projects. », « It cannot contain restricted strings such as `google` and `ssl`. », « After project creation, the project ID is permanent. » Motif retenu : `^[a-z][a-z0-9-]{4,28}[a-z0-9]$`, qui traduit les quatre premières règles (6 à 30 caractères, minuscules, chiffres et tiret, début par une lettre, fin sans tiret), et un refus de `google` et `ssl` dans le schéma. La liste des chaînes réservées est introduite par « such as » : elle n'est pas close, le schéma n'en connaît que deux. L'unicité ne se vérifie pas hors de Google.

**Région GCP.** Source : <https://docs.cloud.google.com/compute/docs/regions-zones>, lue le 2026-12-01. La page ne définit pas le motif d'un nom de région. Elle dit : « A standard zone name contains two parts: the region and the zone in the region », avec l'exemple `us-central1-a` pour la zone `a` de la région `us-central1`. Les noms du tableau (europe-west9 et europe-west10, us-central1, northamerica-northeast1, me-central2, australia-southeast1, africa-south1, asia-southeast3 entre autres) ont tous la forme lettres, tiret, lettres, chiffres. Motif retenu, déduit de ce tableau et non écrit par la source : `^[a-z]+-[a-z]+[0-9]{1,2}$`, borné à 30 caractères. Une région future d'une autre forme serait refusée jusqu'à une nouvelle version du schéma : l'échec est sûr. Le schéma ne dit pas si la région existe, ni si le catalogue la couvre.

**Compte GitHub.** Source : <https://docs.github.com/en/enterprise-cloud@latest/admin/managing-iam/iam-configuration-reference/username-considerations-for-external-authentication>, lue le 2026-12-01. « Usernames for user accounts on GitHub can only contain alphanumeric characters and dashes (`-`). », « normalized usernames also can't start or end with a dash. They also can't contain two consecutive dashes. », « must not exceed 39 characters ». La page traite l'authentification externe d'Enterprise Cloud (limite de 30 caractères avec résidence des données) : la lecture pour un compte GitHub ordinaire est une déduction. Motif retenu : `@` puis `[A-Za-z0-9]+(-[A-Za-z0-9]+)*`, 39 caractères au plus (anticipation par regard avant, valable en ECMA 262 comme en Python).

**Équipe GitHub.** Source : <https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners>, lue le 2026-12-01. Un propriétaire s'écrit « the standard `@username` or `@org/team-name` format » ; une équipe doit être visible et avoir le droit d'écriture, et les comptes et équipes doivent avoir un accès `write` explicite au dépôt. Une adresse e-mail est acceptée par GitHub (« an email address that has been added to their account »), mais le schéma la refuse : elle exposerait une adresse personnelle dans un dépôt public, et GitHub la refuse pour un compte géré. Le nom de l'organisation : aucune page lue ne donne sa règle, le schéma reprend celle d'un compte (déduction). Le `slug` d'une équipe : <https://docs.github.com/en/rest/teams/teams>, lue le 2026-12-01, dit que GitHub le tire du nom (« replaces special characters in the name string, changes all words to lowercase, and replaces spaces with a - separator », exemple `My TEam Näme` devenu `my-team-name`), sans donner les caractères permis ni la longueur. Motif retenu, restrictif et non sourcé : `[a-z0-9]+(-[a-z0-9]+)*`. Un slug avec un point ou un tiret bas serait refusé à tort : ce risque est connu, il se lèvera sur un cas réel.

**Non vérifié.** La règle de nom d'une organisation, les caractères permis d'un slug d'équipe et sa longueur maximale, la liste complète des chaînes réservées d'un identifiant GCP, l'existence d'une région. La borne de 100 caractères d'un propriétaire est un choix défensif de [DEV], non un fait de GitHub. La page « creating a team » ne dit rien du slug (lue le 2026-12-01).

## Points non vérifiés, avec leur porteur

| Point | Porteur | Tâche |
| --- | --- | --- |
| `data` imbriqué et clé hors question dans `run_copy` | [DEV] | T010 |
| Contenu de `_commit` pour un commit sans étiquette, relu par `copier update` | [DEV], phase 4 | T010 |
| `pattern` de python-jsonschema face à un saut de ligne final : levé le 2026-12-01 (RS-06), `$` l'accepte | [DEV] | T015 |
| Règle de nom d'une organisation GitHub, caractères et longueur d'un slug d'équipe, chaînes réservées complètes d'un identifiant GCP (RS-15) | [DEV] | T013 |
| Version de Python de macOS et des distributions visées | [DEV] | T001 |
| Outil du verrou à empreintes, âge de 7 jours de chaque version | [DEV], [SECU] | T003 |
| Affichage du C4 par la version de Mermaid de GitHub | Lucas | T088 |
| Sources officielles des standards `jwt`, `openid-connect`, `smtp` | [ARCHI] | T030 |
| Compatibilité de la reprise du chargeur YAML du catalogue | [DEV] | T023 |
| Un champ ouvert bloque-t-il l'usage d'une option du catalogue (lecture du principe IV) | DSI, Lucas | T033, T042 |
