# ADR-020. Un seul modèle Copier à la racine du dépôt, avec un sous-dossier pour racine de rendu

| Champ | Valeur |
| --- | --- |
| Statut | proposé |
| Date | 2026-12-02 |
| Auteur | [ARCHI], rédigé par [DEV] sur les essais des tâches T009 et T010 |
| Décideur | Lucas, en attente |
| BENCH lié | aucun : le choix du moteur est celui de [BENCH-002](../benchmarks/BENCH-002-moteur-templates.md) ; ici, la disposition se tranche par des essais d'exécution (`tests/blueprint/trial/`), pas par une grille |
| Remplace | aucun |

## Contexte et problème

Le blueprint SaaS B2B doit se générer depuis la spec par Copier ([ADR-002](ADR-002-moteur-templates.md)), avec deux couches de cible (`local`, `gcp`) dont l'une peut manquer (FR-012). Le golden repo `golden/saas-b2b/` devient le rendu du blueprint à l'étape 12 (FR-015). Le `CLAUDE.md` décrivait trois dossiers `blueprints/saas-b2b/{common,local,gcp}`, que Copier ne sait pas rendre : un modèle n'a qu'une racine.

Contraintes : le blueprint ne contient aucun `_tasks`, `_migrations` ni `_jinja_extensions` (ADR-002, condition 6). Les fichiers des workflows GitHub (`${{ }}`) et des Taskfiles (`{{.VAR}}`) portent une syntaxe qui ressemble à Jinja et que Renovate surveille (S23). La génération passe toutes ses réponses en données, sans question posée (FR-010). Le projet généré doit garder ses modifications à la mise à jour (FR-013, R-11). Le point de départ est RS-01 à RS-05 de [research.md](../../specs/002-blueprint-spec-cli/research.md), complétés par les essais.

## Options considérées

| Option | Score BENCH (sur 100) | Verdict | Raison principale |
| --- | --- | --- | --- |
| A. Un `copier.yml` à la racine du dépôt de CELIAN, `_subdirectory: blueprints/saas-b2b`, dossiers dont le nom est une condition, suffixe `.jinja` sur les seuls fichiers à variables | non notée (essais T009 et T010) | retenue | Un seul modèle, un seul jeu d'étiquettes Git, aucun dépôt de plus ; les essais passent |
| B. Un dépôt séparé pour le blueprint | non notée | écartée | Repli prévu si l'essai de `_subdirectory` échouait ; il a réussi. Coûte un dépôt de plus à protéger, versionner et relire |
| C. Délimiteurs Jinja personnalisés (`_envops`) | non notée | écartée | La documentation n'en donne qu'un exemple, pour Copier 5 ; chaque fichier du golden repo en subirait les conséquences. Le bloc `{% raw %}` suffit (essai) |
| D. Suffixe de gabarit vide | non notée | écartée | Rendrait tous les fichiers, workflows compris |
| E. Trois modèles côte à côte (`common`, `local`, `gcp`) | non notée | impossible | Copier n'a qu'une racine de modèle par rendu |

## Décision

Un seul modèle Copier. Le `copier.yml` est à la racine du dépôt de CELIAN et porte `_subdirectory: blueprints/saas-b2b`. Le contenu de ce sous-dossier est le rendu : la couche commune à sa racine, `local/` et `gcp/` en dossiers dont le nom est une condition, par exemple `{% if 'local' in targets %}local{% endif %}`. Le suffixe `.jinja` (défaut de Copier) ne se pose que sur un fichier qui porte une variable ou une condition ; les autres sont copiés tels quels. Quand un fichier à variables contient une syntaxe étrangère, celle-ci passe dans `{% raw %}`. Les dossiers `blueprints/saas-b2b/{common,local,gcp}` de la phase 0 disparaissent.

Le golden repo devient le rendu du blueprint. `.copier-answers.yml` n'y est pas versionné : il change à chaque commit du blueprint et nomme un chemin local. Il s'écrit par le modèle `{{_copier_conf.answers_file}}.jinja`, exclu de la comparaison `diff -r` du golden repo, comme `celian.lock.yaml`. Un test à part en vérifie l'existence et les clés.

### Ce que les essais ont établi

Copier 9.19.1, Git 2.54.0 (Apple Git-157), macOS arm64, le 2026-12-02. Les 20 essais passent (22 tests avec ceux de la chaîne d'outils), la fixture est un mini-blueprint de 13 fichiers dans un dépôt Git créé par le test. Le passage sur Linux revient au job `cli` de la CI, qui lance `tests/blueprint` : il n'est pas encore lu.

| Essai | Résultat |
| --- | --- |
| `_subdirectory` depuis un `copier.yml` à la racine | Le rendu ne contient ni `docs/`, ni `specs/`, ni `blueprints/`, ni `copier.yml` du dépôt |
| Dossier dont le nom est une condition | Présent quand la condition est vraie, absent quand elle est fausse (cibles `local`, `gcp`, les deux, aucune). Un nom rendu vide est omis |
| Fichier sans suffixe qui contient `${{ }}` et `{{.VAR}}` | Copié octet pour octet |
| Fichier `.jinja` avec un bloc `{% raw %}` | La syntaxe étrangère sort intacte |
| Fichier avec suffixe voisin d'un fichier sans suffixe | Le fichier sans suffixe est masqué |
| Rendu de la fixture | Identique à l'arbre attendu par `diff -r`, sauf `.copier-answers.yml` |
| `run_copy` avec `data`, question de type `yaml` | Un dictionnaire imbriqué et une liste passent et sont rendus tels quels |
| Clé de `data` qui n'est pas une question | Absente de `.copier-answers.yml`, mais lisible par les gabarits. Une faute de frappe dans une clé ne produit donc aucune erreur |
| Question sans défaut, sans `data`, `defaults=True` | `ValueError` « Question "project_name" is required », rien d'écrit |
| Fichier de réponses | Écrit par `{{_copier_conf.answers_file}}.jinja`. Contient `_commit`, `_src_path` (chemin du modèle quand il est local) et les réponses |
| `_commit`, commit sans étiquette | `git describe --tags --always`, donc un SHA abrégé, pas le SHA demandé |
| `_commit`, commit étiqueté | `v1.0.0` sur l'étiquette ; `v1.0.0-1-g<sha abrégé>` un commit plus loin |
| `_skip_if_exists` | Un fichier modifié par le projet reste intact à la seconde génération ; un fichier supprimé est recréé ; un fichier non listé est réécrit |
| `unsafe` et réglages | Un modèle avec `_tasks` est refusé (`UnsafeTemplateError`) et rien ne s'exécute. Avec une entrée `trust` dans le fichier de réglages, le même modèle s'exécute |
| 700 fichiers (500 sans suffixe, 200 `.jinja`) | 7,16 s, 7,32 s, 7,27 s, clone du modèle compris |

### Conséquences pour la CLI (étapes 4 et 7)

- La CLI appelle `run_copy` avec `defaults=True` et toutes les réponses en `data`. Une réponse oubliée lève une erreur au lieu de poser une question. Une clé de `data` mal écrite ne lève rien : la CLI valide les clés contre les questions du `copier.yml` avant l'appel.
- `_commit` n'est jamais le SHA demandé. Avec les étiquettes de release-please, il vaudra `<étiquette>-<n>-g<sha abrégé>`. Le contrôle de l'ADR-002, condition 4, lit le SHA abrégé après `-g`, ou le SHA entier si aucune étiquette n'existe, et le compare au dépôt de CELIAN. Le SHA entier de la génération s'écrit dans `celian.lock.yaml` (RS-04), pas dans `.copier-answers.yml`.
- `_src_path` est un chemin local quand le modèle est un dossier. Le contrôle de la condition 4 dit quelle forme il accepte (chemin du clone de la CLI, ou adresse du dépôt de CELIAN) : question ouverte pour la phase 4.
- La CLI retire de son environnement les variables `GIT_DIR`, `GIT_WORK_TREE` et `GIT_INDEX_FILE` avant d'appeler Copier. Observé : sous une variable `GIT_DIR` héritée, les 20 essais échouent avec « Unknown revision », parce que les appels Git de Copier visent le dépôt de l'appelant. Nettoyer l'environnement de plumbum, la couche que Copier utilise pour lancer Git, a suffi à les remettre au vert. L'explication probable est que plumbum copie l'environnement à son import ; elle n'a pas été confirmée dans son code.
- Un `git clone` local fait juste après un commit peut échouer (« failed to copy file ... No such file or directory ») : Git regroupe en arrière-plan les objets lâches de la source pendant la copie. Vu avec 700 fichiers ; mis à zéro par `gc.auto=0` et `maintenance.auto=false` sur le dépôt de départ. La cause exacte n'est pas établie (la page `git-maintenance` donne 100 objets lâches par défaut pour sa tâche `loose-objects`, valeur compatible avec l'observation). Le risque ne touche qu'une génération depuis un clone local fraîchement commité, pas depuis un dépôt publié.

## Conséquences

### Positives

- Un modèle, un dépôt, un jeu d'étiquettes : la version du blueprint est celle du générateur.
- Les fichiers sans variable sont identiques dans le blueprint et dans le rendu. Le compte des fichiers `.jinja` mesure la dette de gabarit.
- Les workflows et les Taskfiles restent intacts, donc surveillés par Renovate sans règle de plus.
- Le rendu de 700 fichiers prend 7 secondes sur un poste de développement : la génération tient dans le budget de 15 minutes du critère d'acceptation.

### Négatives

- Risque « 1 modèle = 1 dépôt ». Copier recommande un dépôt par modèle (documentation, section `subdirectory`). Un second blueprint (data, IoT) dans le même dépôt irait contre cette recommandation : il se règle alors par un dépôt par blueprint. À suivre au titre de R-11 et R-22.
- Une condition dans un nom de dossier ne se lit pas bien dans un éditeur ni dans un diff. Le contrat `blueprint-layout.md` en fixe l'écriture.
- Une clé de `data` hors question passe sans erreur (voir plus haut) : coût de validation reporté sur la CLI.
- L'essai n'a été passé que sur macOS. Les noms de dossier avec accolades, espaces et apostrophes restent à voir sur le runner Linux de la CI.

### Effet sur les cibles hors MVP

Aucun. Une cible de plus serait un dossier conditionnel de plus. AWS, Azure et l'on-prem ne demandent aucun changement de disposition.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | La disposition tient par `tests/blueprint/trial/`, lancé par le hook `blueprint-tests` et par la CI |
| II. Spec abstraite, catalogue concret | respecté | La disposition ne nomme aucun service ; les services concrets viennent des options résolues |
| III. Managé sur le cloud, open source ailleurs | sans objet | Aucune techno de cible n'est choisie ici |
| IV. Catalogue traçable | sans objet | Aucune entrée au catalogue |
| V. Gouvernance ouverte d'abord | respecté | Copier est déjà retenu (ADR-002) ; aucune dépendance de plus |
| VI. Récent mais éprouvé | respecté | Copier 9.19.1, dans la borne `<10` de l'ADR-002. L'option retenue ne touche aucun critère éliminatoire |
| VII. Une commande pour démarrer | respecté | Le rendu passe par `celian generate` ; 7 secondes pour 700 fichiers |
| VIII. Aucun fait de mémoire | respecté | Faits des sources ci-dessous ou relevés par essai, avec outil et date |
| IX. Aucun secret dans le dépôt | respecté | La fixture ne contient aucun secret ; les essais n'en créent pas |
| X. Aucune dépense cloud sans accord | respecté | Aucun appel cloud ; les essais restent sur le disque |

### Dérogations

Aucune.

## Condition de révision

Cette décision se rouvre si l'un de ces faits se présente :

- l'essai de la CI sur Linux échoue sur un nom de dossier conditionnel : repli sur un nom de dossier fixe et un fichier exclu (`_exclude`), à écrire dans un nouvel ADR ;
- un second blueprint entre dans le dépôt : un dépôt par blueprint ;
- une version de Copier hors de la borne `<10` change le comportement de `_subdirectory` ou des noms rendus vides ;
- le nombre de fichiers `.jinja` du blueprint dépasse ce que l'inventaire (T052) juge relisible.

## Sources

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| <https://github.com/copier-org/copier/blob/v9.19.1/docs/configuring.md> | 2026-12-02 | `_subdirectory` comme racine de modèle ; nom de dossier conditionnel sans suffixe ; fichier à suffixe voisin qui masque l'autre ; `_skip_if_exists` ; recommandation « 1 template = 1 Git repository » |
| <https://github.com/copier-org/copier/blob/v9.19.1/docs/creating.md> | 2026-12-02 | Fichier de réponses écrit par `{{_copier_conf.answers_file}}.jinja` |
| `copier/_template.py` (`commit`, `commit_hash`), `copier/_main.py` (`_ask`, `_answers_to_remember`), tag v9.19.1 | 2026-12-02 | `_commit` est la sortie de `git describe --tags --always` ; une réponse requise manquante avec `defaults` lève `ValueError` ; seules les questions entrent dans les réponses (lu dans la copie installée par le hook) |
| <https://git-scm.com/docs/git-maintenance> | 2026-12-02 | `maintenance.auto` vaut vrai par défaut, la maintenance se détache en arrière-plan, `maintenance.loose-objects.auto` vaut 100 par défaut |
| `specs/002-blueprint-spec-cli/research.md`, RS-01 à RS-05 | 2026-12-01 | Lectures de la documentation et du code de Copier par [ARCHI] |
| Essais `tests/blueprint/trial/` | 2026-12-02 | Les résultats du tableau « Ce que les essais ont établi », relevés par `pre-commit run blueprint-tests` |

## Notes de mise en oeuvre

### 2026-12-02, étape 8 (décisions du DSI)

Ces notes précisent la décision sans la changer.

- Propriétaire `celian`. Un fichier de CELIAN que le rendu ne contient jamais (`copier.yml`, l'inventaire, le script `tests/golden/x01-standalone-copy.sh`) ne se range pas dans `golden/saas-b2b/`. L'inventaire ne liste que le golden : il ne contient plus `x01`, que l'étape 12 a sorti de `golden/saas-b2b/tests/export/` vers `tests/golden/` (D7, 2026-12-02). La valeur `celian` reste admise par le contrôle de forme (ni gabarit, ni variable, ni `_skip_if_exists`) pour un fichier de golden qui devrait un jour rester chez CELIAN ; les tests vérifient que `x01` est hors du golden et absent de tout rendu.
- Les questions de `copier.yml` perdent `kubernetes_minor`, `postgres_major` et `cache_engine_line`, constantes du blueprint (RS-02) ; elles gagnent `repository` et `open_fields`. La liste est dans `contracts/blueprint-layout.md`.
- Le README est scindé (D5) : `README.md` court au projet, `docs/blueprint.md` au blueprint. `_skip_if_exists` est la liste « projet » de l'inventaire, un fichier de racine précédé d'une barre oblique : sans elle, un nom sans barre se lit à toute profondeur (gitignore, `pathspec`, `copier/_main.py` de la version 9.19.1, lu le 2026-12-02).
- Le blueprint garde `renovate.json`, `Taskfile.yml` et `.betterleaks.toml` (D3). Ce que `copier update` fait d'une modification locale de ces fichiers se prouve en phase 4 (R-11).
