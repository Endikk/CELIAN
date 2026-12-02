# Contrat : la CLI `celian`, commandes `validate` et `generate`

Nom de l'exécutable et des commandes provisoire : les noms définitifs se fixent en phase 5 (ADR-003, « Portée »). Phase 3 : deux commandes, aucune autre (FR-017). La mise à jour d'un projet est de la phase 4.

## `celian validate <spec> [--catalog DIR]`

Lit la spec, la valide contre le schéma, applique les règles de `contracts/spec-v1.md`, puis la résout contre le catalogue. Ne crée aucun fichier.

| Sortie | Quand |
| --- | --- |
| code 0, une ligne `ok: <spec>: valid, N bricks resolved` | la spec passe le schéma, les règles et la résolution |
| code 1, une ligne `error: ...` par erreur, sur la sortie d'erreur | la spec est refusée par le schéma, une règle ou la résolution ; toutes les erreurs en une passe |
| code 2, un message qui nomme la condition | l'environnement refuse : Python, Copier ou Jinja2 sous le plancher, schéma introuvable, catalogue illisible |

Le catalogue par défaut est `catalog/` du dépôt qui porte la CLI. `--catalog` le remplace pour les tests.

Paquet installé hors du dépôt (E1-15) : les défauts de `--schema` et de `--catalog` se calculent depuis le dépôt et ne servent pas, la CLI ne les devine pas ailleurs. L'appelant passe `--schema` et `--catalog`. Le schéma d'entrée de catalogue n'a pas d'option : il se lit sous le nom `catalog-entry.schema.json` dans le dossier du `--schema` donné (dans le dépôt, `schema/` porte les deux). S'il y manque, code 2 et un message qui nomme son chemin.

Un refus de la résolution porte sa règle : `[pending]` (champ ouvert bloquant sur l'option, H14 ; un champ ouvert non bloquant sort en avertissement, voir plus bas), `[status]` (statut autre que `active`), `[not-covered]` (option que la matrice ne couvre pas), `[not-offered]` (option non proposée), `[no-entry]` (aucune entrée pour la cible), `[abstract-value]` (valeur que l'entrée ne sert pas).

Deux règles s'y ajoutent : `[combination]` (couple de cibles et de profil hors des cinq lignes du data-model, ou `hosting` sans `gcp`) et `[unclassified]` (échec fermé : un cas qu'aucune autre règle ne classe). La résolution est tout ou rien : une erreur, et aucune brique ne sort. `N` compte les briques distinctes, pas les couples brique et cible. Un champ ouvert non bloquant de l'option retenue sort en `warning: <brique> on <cible>: <champ> open, owner <porteur>` sur la sortie d'erreur, une ligne par champ, sans changer le code ; la résolution expose la même liste (`open_fields`) au README du projet généré (« à faire avant le premier apply », étape 7 ou 8). Un champ bloquant d'un compagnon refuse seulement les profils qui en ont besoin (`profiles`, ADR-022), les autres reçoivent l'avertissement. Les messages de la CLI sont en anglais. Chemin d'une erreur : `/hosting/<brique>/mode` sur `gcp`, `/components/<brique>` sur `local`, `/targets/<i>` pour une brique que la cible apporte. Écarts E5b-3 à E5b-6.

## `celian generate <spec> <destination> [--blueprint-ref SHA]`

Fait `validate`, puis rend le blueprint.

1. Contrôles avant tout rendu : `validate` passe ; la destination n'existe pas, ou existe vide ; Copier et Jinja2 sont au plancher ou au-dessus (ADR-002, condition 1) ; le blueprint est celui du dépôt de CELIAN (condition 3) ; le `copier.yml` ne lance aucun code (condition 6). Ce dernier contrôle lit le `copier.yml` du commit rendu comme un arbre YAML (chargeur strict, sans construire d'objet), et non par recherche dans le texte : une clé écrite avec un échappement (`"\x5ftasks"`) ou un tag posé par une directive `%TAG` y échapperait. Il refuse toute clé de premier niveau qui commence par `_` hors d'une liste blanche (`_subdirectory`, `_skip_if_exists`, les deux options que le `copier.yml` de la racine utilise), donc `_tasks`, `_migrations`, `_jinja_extensions` et `_templates_suffix` (le suffixe est toujours `.jinja`, pour que chaque gabarit soit lu par la garde, décision D11 du DSI du 2026-12-02), et tout tag qui n'est pas un tag YAML standard, donc `!include` (un fichier inclus échapperait à l'examen, écart E7-4). `_subdirectory` se lit dans le même arbre. Les fichiers `*.jinja` du dossier rendu sont encore cherchés dans leur texte pour ces trois clés. Enfin, le dossier rendu, listé par `git ls-tree -r -z`, ne contient ni lien symbolique (mode 120000) ni sous-module (mode 160000) : Copier remplace un lien par le fichier visé tant que `preserve_symlinks` reste à `False` (<https://copier.readthedocs.io/en/stable/configuring/>, relu le 2026-12-02), et un sous-module sort du commit lu. Chaque refus cite ADR-002, condition 6.
2. `--blueprint-ref` est un SHA de commit complet de 40 caractères ; par défaut, le SHA de `HEAD` du dépôt qui porte la CLI. Une étiquette, une branche ou un SHA abrégé est refusé.
   Garde inerte tant que `generate` n'a pas d'option `--source` : la CLI passe `DEFAULT_BLUEPRINT` pour `source` et pour `celian_root`, deux valeurs égales par construction, donc la comparaison de `source_refusals` (ADR-002, condition 3) ne peut pas refuser. Le blueprint rendu est celui du dépôt qui porte la CLI parce que rien ne permet d'en désigner un autre. Si une option `--source` est un jour ajoutée, la garde devient la barrière et son test (`tests/cli/test_guards.py`, source d'un autre dépôt) la couvre déjà (écart E7-23).
3. Réglages de Copier : la CLI crée un fichier de réglages sans liste `trust` dans un dossier temporaire et le désigne par `COPIER_SETTINGS_PATH` pour la durée de l'appel (condition 7). L'appel est `run_copy` avec `unsafe` à faux ; jamais `--trust` (condition 5).
4. Données : la CLI donne à Copier le nom du projet, les cibles, le profil, le projet et la région GCP, le dépôt (`project.repository`, obligatoire sous `gcp`), les propriétaires, les valeurs de `platform.yaml` que le catalogue ou le blueprint fixent, et pour chaque brique l'option résolue. Elle donne aussi les deux blocs Mermaid de `contracts/c4-architecture.md`.
5. Elle copie la spec validée telle quelle, octet pour octet, dans le projet (`celian.spec.yaml` à la racine), et écrit `celian.lock.yaml` : SHA du blueprint, version du schéma, option résolue de chaque brique et sa date de vérification (ENF-06, H15). Ces deux fichiers servent la traçabilité ; `celian.lock.yaml` dépend du commit du blueprint, comme `.copier-answers.yml`.
6. Elle initialise le dépôt Git du projet et n'y fait pas de commit : le premier commit conforme est une affaire de la phase 5. Elle affiche la durée de chaque étape (FR-019).

La CLI ne lance jamais `tofu`, `gcloud`, `kubectl` ni `docker` ; elle n'ouvre aucune connexion réseau, hors le clone que Copier fait d'un blueprint désigné par une adresse, ce qui n'arrive pas en phase 3 (blueprint local) ; elle ne lit aucun secret (FR-018).

## Codes de sortie de `generate`

Confirmés par le DSI le 2026-12-02 (D9) : 0 la génération a eu lieu ; 1 la spec est refusée (schéma, règle, résolution), rien n'est écrit ; 2 tout le reste (environnement sous son plancher, garde, destination, schéma ou catalogue illisible, échec de Copier, de Git ou du disque). Un échec de Copier est une erreur de code 2 avec le message de Copier, sans trace de pile.

## Ce que la CLI ne fait pas en phase 3

Aucun `update`, aucun contrôle de `_src_path` ni de `_commit` avant une mise à jour (ADR-002, condition 4 : phase 4), aucune lecture de conflits Git (condition 9 : phase 4), aucun entretien, aucun appel à un modèle de langage.

## Installation

Paquet Python standard. Le poste de développement lance les tests par `pre-commit` (hook `cli-tests`) ; la CI installe le paquet avec son verrou à empreintes. Aucun import ni appel d'uv dans le code (ADR-003, condition 1). Version minimale de Python : 3.12, à confirmer par T001.
