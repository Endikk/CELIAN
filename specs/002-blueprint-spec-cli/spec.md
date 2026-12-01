# Feature Specification: blueprint SaaS B2B, spec projet v1 et CLI

**Feature Branch**: `docs/spec-blueprint-saas-b2b`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "Phase 3 de CELIAN, après la GATE 2 du 2026-12-01. Une spec projet abstraite (JSON Schema 2020-12 dans `schema/`, ADR-001) décrit un projet SaaS B2B : cibles `local` et `gcp`, profil local, briques abstraites, et pour chaque brique sur un cloud son mode d'hébergement (`managed` ou `self-hosted`) avec une raison en une phrase (US-013). La CLI Python (`cli/`, ADR-003) la valide, la résout contre le catalogue (ADR-009, complété des briques base, cache, identité, courrier de test et miroir), puis appelle Copier (ADR-002) sur un seul blueprint `blueprints/saas-b2b/`, tiré du golden repo, dont `local/` et `gcp/` sont des dossiers conditionnels. Le golden repo devient le rendu du blueprint, régénéré et comparé par la CI. Chaque projet généré porte le schéma C4 de son architecture, contexte et conteneurs, en Mermaid, généré depuis la spec et rendu par GitHub (ajout de Lucas du 2026-12-01). Génération croisée en CI : cibles `local`, `gcp`, les deux ; profils `lite` et `standard`. Hors phase : la matrice complète et la mise à jour de N à N+1 (phase 4), le plugin et l'entretien (phase 5), AWS, Azure, on-prem."

Le golden repo `golden/saas-b2b/` existe, construit à la main et validé à la GATE 2.
La phase 3 en tire le blueprint, le schéma de spec et la CLI qui les relient. Les
choix de technos sont faits : ADR-001 (format de la spec), ADR-002 (Copier),
ADR-003 (CLI en Python) et ADR-009 (catalogue), sous la constitution 2.0.0. Cette
spécification dit ce que la phase doit permettre et comment on le vérifie ; le plan
dira comment la construire.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Valider une spec projet avant de générer (Priority: P1)

Une personne écrit ou modifie à la main la spec de son projet, un fichier YAML. Elle
lance la validation de la CLI. Si la spec est conforme, la commande le dit. Sinon,
elle liste chaque erreur avec le chemin du champ fautif et la raison en une phrase,
toutes en une seule passe, et ne génère rien.

**Why this priority**: sans spec validée, rien ne se génère (US-003). C'est aussi le
seul morceau de la phase qu'on peut livrer et tester seul, sans Copier ni blueprint.

**Independent Test**: passer à la CLI chaque exemple valide et chaque exemple invalide
du dépôt, et comparer le résultat à celui que le fichier annonce.

**Acceptance Scenarios**:

1. **Given** les exemples valides du dépôt, **When** la CLI les valide, **Then** chacun est accepté.
2. **Given** une spec qui porte trois erreurs (un champ inconnu, une cible hors matrice, un nom de projet hors motif), **When** la CLI la valide, **Then** elle liste les trois, chacune avec son chemin et sa raison, et rend un code de sortie d'échec.
3. **Given** une spec qui nomme un service du catalogue à la place d'une brique abstraite (par exemple `cloud-sql` ou `Valkey` pour le cache), **When** la CLI la valide, **Then** elle la refuse, et un test vérifie qu'aucun nom de service du catalogue n'est accepté nulle part dans la spec (principe II, US-003).
4. **Given** un fichier YAML qui utilise une étiquette d'objet Python, un alias ou une clé en double, **When** la CLI le lit, **Then** elle le refuse sans rien exécuter et nomme la ligne ou la clé fautive (ADR-001, condition 1).
5. **Given** une spec sans la version de son schéma, ou avec une version que la CLI ne connaît pas, **When** la CLI la valide, **Then** elle refuse en le disant.

---

### User Story 2 - Générer le dépôt d'un projet depuis sa spec (Priority: P1)

La même personne, avec une spec valide, lance la génération. La CLI traduit chaque
brique abstraite en service concret par le catalogue, appelle Copier sur le blueprint
et écrit un dépôt Git complet : API .NET, front React, base, cache, manifestes
Kubernetes, CI, conventions Git, documentation, et le code OpenTofu si la cible `gcp`
est choisie. La spec est copiée dans le dépôt, versionnée avec lui. Une seconde
génération depuis la même spec et la même version du blueprint donne les mêmes fichiers.

**Why this priority**: c'est le produit déterministe de CELIAN (US-004). Sans lui,
l'entretien de la phase 5 n'a rien à piloter.

**Independent Test**: générer deux fois depuis la spec du golden repo dans deux
dossiers neufs et comparer les arbres fichier par fichier ; générer depuis une seconde
spec au nom différent et chercher le nom du blueprint dans le rendu.

**Acceptance Scenarios**:

1. **Given** une spec valide qui vise `local` et `gcp`, **When** la CLI génère, **Then** le dépôt contient les couches commune, `local` et `gcp`, et rien d'autre.
2. **Given** une spec qui ne vise que `local`, **When** la CLI génère, **Then** le dépôt ne contient aucun fichier de la couche `gcp` ni aucune référence à elle dans les fichiers communs (tâches, README, CI, kustomize).
3. **Given** une spec qui ne vise que `gcp`, **When** la CLI génère, **Then** le dépôt ne contient aucun fichier de la couche `local` ni aucune référence à elle.
4. **Given** deux générations depuis la même spec, la même version du blueprint et le même catalogue, **When** on compare les deux dépôts, **Then** les arbres sont identiques fichier par fichier, hors fichiers écrits par l'agent (US-004).
5. **Given** une spec au nom de projet différent de celui du golden repo, **When** la CLI génère, **Then** la chaîne `saas-b2b` n'apparaît dans aucun fichier du rendu, hors `.copier-answers.yml`.
6. **Given** une spec invalide, **When** la CLI génère, **Then** elle refuse sans rien créer, avec les erreurs de la validation.
7. **Given** un blueprint qui contient `_tasks`, `_migrations` ou `_jinja_extensions`, une version de Copier ou de Jinja2 sous le plancher, ou une source qui n'est pas un blueprint de CELIAN, **When** la CLI génère, **Then** elle refuse en nommant la condition de l'ADR-002 en cause.

---

### User Story 3 - Choisir et tracer le mode d'hébergement de chaque brique (Priority: P1)

Sur la cible `gcp`, la spec porte, pour chaque brique, son mode d'hébergement,
`managed` ou `self-hosted`, avec la raison du choix en une phrase. La CLI refuse un
mode que le catalogue ne propose pas, et le blueprint rend le service que le catalogue
associe à ce mode.

**Why this priority**: c'est ce que la constitution 2.0.0 (principe III) et US-013
demandent à la spec ; l'entretien de la phase 5 n'écrit que ce champ. Sans lui, la
parité de la spec avec la décision de Lucas du 2026-11-26 n'existe pas.

**Independent Test**: valider une spec `gcp` sans mode pour une brique, avec une raison
vide, avec un mode que le catalogue ne couvre pas, puis une spec complète.

**Acceptance Scenarios**:

1. **Given** une spec qui vise `gcp` et déclare un mode et une raison pour chaque brique, **When** la CLI la valide et la résout, **Then** elle est acceptée et chaque brique reçoit l'option du catalogue qui porte son mode.
2. **Given** une spec `gcp` où une brique n'a pas de mode, ou une raison vide, trop longue ou sur plusieurs lignes, **When** la CLI la valide, **Then** elle refuse en nommant la brique.
3. **Given** une spec qui demande `self-hosted` pour une brique dont l'option libre est `not-covered` au catalogue, **When** la CLI la résout, **Then** elle refuse en disant que la matrice de validation ne couvre pas cette option (principe I, R-43), et ne génère rien.
4. **Given** une brique dont le catalogue n'offre qu'une option couverte, **When** la spec la déclare, **Then** sa raison peut dire que c'est la seule option couverte, sans autre critère (US-013).
5. **Given** une spec qui vise `local` seule, **When** elle porte un mode d'hébergement, **Then** la CLI refuse : aucune question d'hébergement sur le PC (US-013).
6. **Given** un mode `managed` pour une brique, **When** la CLI génère, **Then** aucun nom de service n'est lu dans la spec : le nom vient du catalogue seul.

---

### User Story 4 - Recevoir le schéma C4 de son architecture (Priority: P2)

Une personne qui connaît son projet reçoit son architecture sous forme de code. Le
dépôt généré contient un fichier de documentation avec le schéma de contexte et le
schéma de conteneurs de son projet, écrits en Mermaid, que GitHub affiche dans le
navigateur. Ils sont générés depuis la spec et le catalogue : les cibles choisies, le
profil, le mode d'hébergement de chaque brique et le service concret qui en découle.

**Why this priority**: ajout de Lucas du 2026-12-01, repris dans le critère
d'acceptation du PRD (section 7, « une personne qui connaît son propre projet reçoit
son architecture sous forme de code »). Il passe après la génération, dont il dépend.

**Independent Test**: générer les cinq combinaisons de cibles et de profils, ouvrir
le fichier de chacune et comparer ses éléments à la spec et au catalogue.

**Acceptance Scenarios**:

1. **Given** une spec valide, **When** la CLI génère, **Then** le dépôt contient un fichier d'architecture avec au moins un diagramme de contexte et un diagramme de conteneurs, dans des blocs de code Mermaid.
2. **Given** une spec qui vise `local` et `gcp`, **When** on lit le fichier, **Then** il porte un diagramme de conteneurs par cible choisie, et chaque diagramme ne nomme que les services de sa cible.
3. **Given** une brique en mode `managed` sur `gcp`, **When** on lit le diagramme de conteneurs de `gcp`, **Then** il nomme le service managé du catalogue ; en mode `self-hosted`, il nomme le composant libre et le place dans le cluster.
4. **Given** deux générations de la même spec, **When** on compare le fichier d'architecture, **Then** il est identique.
5. **Given** le fichier d'architecture, **When** un test le lit, **Then** chaque relation relie deux éléments déclarés, aucun identifiant n'est dupliqué, et aucun nom de service ne vient d'ailleurs que du catalogue.
6. **Given** le fichier poussé sur GitHub, **When** Lucas l'ouvre dans le navigateur, **Then** les diagrammes s'affichent. Ce point ne se prouve pas hors de GitHub (voir les hypothèses).

---

### User Story 5 - Faire du golden repo le rendu du blueprint (Priority: P2)

L'architecte ne maintient plus deux copies. Le golden repo est le rendu de la spec
d'exemple par le blueprint, régénéré par une commande et comparé par la CI. Une
modification se fait dans le blueprint, jamais dans le golden repo.

**Why this priority**: sans cela, la double maintenance du golden repo et du blueprint
fait dériver l'un des deux (risque à ouvrir, plan de phase 3). Le golden repo reste la
preuve que le blueprint produit un dépôt qui a déjà fonctionné.

**Independent Test**: régénérer le golden repo dans un dossier neuf depuis la spec
d'exemple et comparer à `golden/saas-b2b/`.

**Acceptance Scenarios**:

1. **Given** la spec d'exemple du golden repo, **When** la CLI génère dans un dossier neuf, **Then** le rendu égale `golden/saas-b2b/`, hors des variables que l'inventaire liste (nom du projet, valeurs de `platform.yaml`, noms d'hôte) et hors des fichiers de traçabilité qui dépendent du commit du blueprint (`.copier-answers.yml`, `celian.lock.yaml`).
2. **Given** une modification à la main d'un fichier du golden repo, **When** la CI tourne, **Then** elle échoue en nommant le fichier, parce que le rendu ne l'égale plus.
3. **Given** une modification du blueprint, **When** le golden repo n'est pas régénéré dans la même PR, **Then** la CI échoue de la même façon.
4. **Given** le rendu complet, **When** la CI lance les jobs du golden repo qui ne demandent aucun cloud (contrôles statiques, tests unitaires, `e2e-lite` sur kind, scan des images), **Then** ils passent sur le dépôt rendu.

---

### User Story 6 - Générer toutes les combinaisons de cibles et de profils (Priority: P2)

Chaque combinaison de cibles et de profils que le MVP propose se génère et passe les
contrôles qui n'ont pas besoin d'un cluster : une cible seule ne traîne rien de
l'autre, et la combinaison complète passe les jobs du golden repo.

**Why this priority**: le principe I interdit de proposer une combinaison que rien ne
teste. La matrice complète arrive en phase 4 ; la phase 3 pose son premier étage, le
rendu et les contrôles statiques.

**Independent Test**: lancer le job de génération croisée et lire le résultat de
chacune des cinq combinaisons.

**Acceptance Scenarios**:

1. **Given** les combinaisons `local` avec `lite`, `local` avec `standard`, `local` et `gcp` avec `lite`, `local` et `gcp` avec `standard`, et `gcp` seule, **When** le job tourne, **Then** chacune se rend sans erreur.
2. **Given** chaque rendu, **When** les tests de chemins tournent, **Then** aucun fichier d'une couche ne nomme un service d'une autre (S06 du golden repo) et aucun fichier hors de `local/` ne nomme un outil propre au PC.
3. **Given** le rendu `local` et `gcp`, **When** le test de parité tourne, **Then** il passe ; sur un rendu à une seule cible, il n'est pas généré.
4. **Given** une combinaison que la matrice ne couvre pas, **When** une spec la demande, **Then** la CLI la refuse (principe I).

---

### User Story 7 - Compléter le catalogue des briques du blueprint (Priority: P2)

Le catalogue décrit la base, le cache, l'identité, le courrier de test et le miroir de
registres, chacun avec sa licence, sa gouvernance, son statut, la date de sa dernière
vérification et ses sources, par cible et par option d'hébergement. Le contrôle du
catalogue passe, et la charge de relecture du catalogue complet est mesurée.

**Why this priority**: la résolution de la spec en dépend, et l'ADR-009 renvoie à la
phase 3 la mesure de la charge de relecture.

**Independent Test**: lancer le contrôle du catalogue sur le dossier complet, puis sur
des entrées invalides (type absent sur `local`, option non couverte marquée proposée).

**Acceptance Scenarios**:

1. **Given** les entrées `database`, `cache`, `identity` et `test-mail`, et le miroir de registres porté par la cible `local` du cluster, **When** le contrôle du catalogue tourne, **Then** il passe, et chaque entrée porte les cinq champs du principe IV.
2. **Given** le courrier de test, qui n'a aucun service sur `gcp` (ADR-014), **When** l'entrée est lue, **Then** elle écrit cette absence par un type de cible dédié, sans service de façade, et le contrôle refuse ce type sur `local` ou pour une brique déclarée par la spec.
3. **Given** une option de catalogue dont un champ ouvert est déclaré bloquant, **When** la CLI la résout, **Then** elle refuse de s'en servir (principe IV) ; **Given** une option dont les champs ouverts ne bloquent pas, **Then** elle s'utilise et la CLI les liste en avertissement.
4. **Given** le catalogue complet, **When** on compte les entrées, les sources et leurs échéances, **Then** le nombre de relectures par mois, la date de la première échéance et le temps estimé par relecture sont écrits (ADR-009, section 3).

---

### Edge Cases

- La spec demande une cible hors matrice (`aws`, `azure`, `onprem`) : la validation la refuse et dit que le MVP ne la couvre pas.
- La spec vise `gcp` sans projet ou sans région, ou vise `local` sans profil : refus, chemin du champ en cause.
- Le nom du projet porte `../`, un espace, une majuscule, ou dépasse la longueur permise : refus avant toute écriture sur disque (ADR-001, condition 4).
- Le fichier de spec dépasse une taille raisonnable, ou contient un alias YAML qui se déploie sur des millions de nœuds : refus sans lecture complète.
- Le dossier de destination existe et n'est pas vide, ou n'est pas un dépôt Git propre : la génération refuse, sans écrire.
- Copier ou Jinja2 est plus ancien que le plancher, ou Python plus ancien que la version minimale : la CLI refuse de démarrer et dit laquelle.
- Un réglage de Copier du poste accorde la confiance à un gabarit : la CLI l'ignore, elle pointe son propre fichier de réglages.
- Le commit du blueprint demandé n'est pas un SHA complet (étiquette, branche, abrégé) : refus.
- Une entrée de catalogue a dépassé ses six mois : le contrôle du catalogue échoue en CI ; le comportement de la CLI chez l'utilisateur quand son catalogue a vieilli est une affaire de la phase 5 (ADR-009, portée).
- La spec demande `self-hosted` pour une brique dont l'option libre existe au catalogue en `offered: false` : refus avec la raison de la matrice.
- Un nom de service du catalogue apparaît dans la spec, dans un champ de texte libre (la raison, la description) : ce n'est pas un champ de brique ; la règle porte sur les valeurs des champs de brique, et le test le dit (voir Hypothèses).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Le dépôt MUST contenir le JSON Schema 2020-12 de la spec projet v1 dans `schema/`. Il fixe `$schema`, porte la version qu'une spec suit, refuse toute clé inconnue, ne déclare aucun champ destiné à un secret, ne contient aucun `$ref` distant, et pose un `pattern` strict et une `maxLength` sur toute chaîne qui finit dans un chemin, un nom de ressource ou une commande (ADR-001, conditions 3 et 4 ; US-012).
- **FR-002**: La spec v1 MUST décrire : les cibles (`local`, `gcp`), le profil local (`lite`, `standard`), le projet (nom, description), les briques abstraites que le blueprint SaaS B2B déclare, et, quand `gcp` est visée, le mode d'hébergement de chaque brique avec sa raison (US-013). Elle MUST NOT contenir de nom de service ni d'identifiant de compte ; un test vérifie qu'aucun nom de service du catalogue n'est accepté comme valeur d'une brique (principe II, US-003, US-012).
- **FR-003**: Les exemples de spec MUST être rangés dans `schema/`, valides et invalides, chaque exemple invalide portant dans son en-tête les chemins d'erreur attendus ; la CI MUST les passer à la CLI et comparer le résultat (US-003). L'essai de BENCH-001 MUST être refait sur ce schéma, et son résultat daté dans l'ADR de la spec (condition de révision de l'ADR-001).
- **FR-004**: La commande `validate` MUST lire la spec avec `yaml.safe_load` seul et PyYAML 5.4 au moins, refuser les alias, les clés de fusion et les clés en double, vérifier les dates avec le `format_checker` de python-jsonschema, rapporter toutes les erreurs en une passe avec leur chemin JSON et leur raison, et ne rien écrire sur disque (ADR-001, condition 1 ; US-003).
- **FR-005**: La spec MUST refuser une cible hors matrice (principe I, US-003), une version de schéma inconnue, une combinaison de cibles que la matrice ne couvre pas, un profil sur une spec sans cible `local`, et un mode d'hébergement sur une spec sans cible `gcp`.
- **FR-006**: Le mode d'hébergement d'une brique MUST valoir `managed` ou `self-hosted`, avec une raison obligatoire d'une ligne, bornée. La résolution MUST refuser un mode qui n'a pas d'option couverte et proposée au catalogue, en disant que la matrice ne le couvre pas (principe I, US-013, R-43).
- **FR-007**: Le catalogue MUST recevoir les entrées `database`, `cache`, `identity` et `test-mail`, et le miroir de registres comme composant de la cible `local` de `kubernetes-cluster`, chacune avec licence ou fournisseur, gouvernance, statut, date de vérification et sources lues et datées (principes IV et VIII). Le schéma d'entrée MUST évoluer pour ce que les ADR-011, ADR-013 et ADR-014 demandent (type de cible `absent`, composants de cible, gouvernance individuelle, standards de l'identité et du courrier), et pour qu'un champ ouvert dise s'il bloque l'usage de l'option (H14), sans invalider les entrées existantes.
- **FR-008**: La résolution MUST associer, pour chaque brique et chaque cible visée, une option du catalogue, et refuser une option dont un champ ouvert est bloquant, une entrée dont le statut n'est pas `active`, une option non couverte ou non proposée, et toute brique sans entrée pour la cible. Elle MUST échouer fermé : un cas qu'elle ne sait pas classer est refusé (principes I et IV).
- **FR-009**: Le blueprint `blueprints/saas-b2b/` MUST être un seul modèle Copier, publié par un `copier.yml` à la racine du dépôt avec `_subdirectory`, dont les couches `local/` et `gcp/` sont des dossiers conditionnels et dont le reste est la couche commune. Le suffixe `.jinja` MUST n'être posé que sur les fichiers qui portent une variable ou une condition (ADR-002 ; plan de phase 3).
- **FR-010**: Le blueprint MUST NOT contenir `_tasks`, `_migrations` ni `_jinja_extensions`, et un test de la CI du générateur le vérifie. La CLI MUST NOT appeler Copier avec `--trust` ni `unsafe=True`, MUST pointer `COPIER_SETTINGS_PATH` vers un fichier de réglages sans liste `trust`, et MUST refuser de démarrer avec Copier antérieur à 9.19.0 ou Jinja2 antérieur à 3.1.6 (ADR-002, conditions 1, 5, 6 et 7).
- **FR-011**: La commande `generate` MUST valider la spec et résoudre le catalogue avant toute écriture, ne rendre que le blueprint de CELIAN désigné par un `vcs_ref` qui est un SHA complet de commit, refuser un dossier de destination non vide, écrire le dépôt avec la spec copiée telle quelle, `.copier-answers.yml` et un fichier de traçabilité `celian.lock.yaml` (version du blueprint, options résolues ; ENF-06), et rendre deux dépôts identiques fichier par fichier pour les mêmes entrées (ADR-002, condition 3 ; US-004).
- **FR-012**: Le rendu d'une spec au nom de projet différent MUST ne laisser la chaîne `saas-b2b` dans aucun fichier, hors `.copier-answers.yml`. Un rendu à une seule cible MUST ne contenir aucun fichier de l'autre couche ni aucune référence à elle dans les fichiers communs (tâches, README, CI, kustomize).
- **FR-013**: Le blueprint MUST séparer, par une liste écrite, ce qui reste au projet après la première génération (code de l'application d'exemple et tests de l'équipe, par `_skip_if_exists`) de ce que le blueprint tient à jour (couche socle). La liste MUST se vérifier par un test qui échoue si un fichier du rendu n'est classé dans aucune des deux (mitigation de R-11 ; l'épreuve de la mise à jour est en phase 4).
- **FR-014**: Chaque projet généré MUST contenir un fichier d'architecture avec un diagramme de contexte et un diagramme de conteneurs de type C4, en Mermaid, par cible choisie, générés depuis la spec et le catalogue. Le contenu MUST être déterministe, ne nommer que les services du catalogue de la cible et du mode retenus, ne contenir aucun secret ni identifiant de compte, et passer un test de structure : éléments déclarés, relations valides, identifiants uniques (ajout de Lucas du 2026-12-01).
- **FR-015**: Le golden repo MUST devenir le rendu de la spec d'exemple par le blueprint. La CI MUST le régénérer dans un dossier neuf et le comparer à `golden/saas-b2b/`, hors variables listées et hors `.copier-answers.yml` et `celian.lock.yaml`, qui dépendent du commit du blueprint, et MUST échouer sur toute différence en nommant le fichier. Aucune modification à la main du golden repo n'est admise après cette étape.
- **FR-016**: La CI du générateur MUST rendre les cinq combinaisons de cibles et de profils, passer à chacune les tests de chemins sans cluster, passer à la combinaison complète les jobs du golden repo qui ne demandent aucun cloud, et ne créer aucun dépôt GitHub (principe X).
- **FR-017**: La CLI MUST se publier comme un paquet Python standard sans dépendance à uv, exiger une version de Python supportée, figer ses dépendances par un verrou avec empreintes, et n'offrir en phase 3 que `validate` et `generate` (ADR-003, conditions 1 et 2).
- **FR-018**: La CLI MUST NOT lancer `tofu`, `gcloud`, ni aucune commande qui crée une ressource cloud, ne lit aucun secret et n'en écrit aucun dans un fichier (principes IX et X).
- **FR-019**: La durée de `validate` et de `generate` sur le blueprint complet MUST être mesurée et écrite, rapportée au budget des 15 minutes (R-04, ENF-01).
- **FR-020**: Les workflows du projet généré MUST porter les jobs sur kind que le golden repo ne porte pas aujourd'hui (écart 221 de la spec 001), ou l'ADR de la phase dit pourquoi ils n'y sont pas. La relecture obligatoire des propriétaires du code MUST être posée par un réglage décrit en code ou documenté dans le README du projet généré, au choix de l'ADR (écart 220 de la spec 001).

### Key Entities *(include if feature involves data)*

- **Spec projet**: un fichier YAML qui décrit le projet par des besoins : version du schéma, projet, cibles, profil local, briques abstraites, et sur `gcp` le mode d'hébergement et la raison de chaque brique. Source de vérité, copiée dans le dépôt généré.
- **Brique abstraite**: un besoin que le blueprint sait satisfaire, nommé sans produit (`postgres`, `redis`). La spec en déclare quelques-unes ; d'autres découlent de la cible ou du profil.
- **Mode d'hébergement**: `managed` ou `self-hosted`, par brique et seulement sur `gcp`, avec sa raison.
- **Entrée de catalogue**: la traduction d'une brique en service concret, par cible et par option, avec ses faits datés.
- **Résolution**: le résultat de la traduction d'une spec par le catalogue : pour chaque brique et chaque cible, l'option retenue, ou le refus et sa raison.
- **Blueprint**: le modèle Copier unique, sa couche commune, ses couches `local` et `gcp`, et sa liste de ce qui reste au projet.
- **Combinaison**: un couple de cibles et de profil que le MVP propose et que la CI rend.
- **Schéma C4**: les diagrammes de contexte et de conteneurs d'un projet généré, écrits en Mermaid.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % des exemples valides sont acceptés et 100 % des exemples invalides sont refusés, avec le chemin et la raison que chacun annonce, dans la CI du générateur.
- **SC-002**: Une spec à trois erreurs les rend toutes les trois en une seule exécution de la validation.
- **SC-003**: Deux générations depuis les mêmes entrées donnent des arbres identiques dans 100 % des essais, pour chacune des cinq combinaisons.
- **SC-004**: Le rendu de la spec d'exemple égale le golden repo : 0 fichier différent hors des variables listées et des deux fichiers qui dépendent du commit du blueprint.
- **SC-005**: Les cinq combinaisons se rendent et passent les tests de chemins sans cluster : 5 sur 5 ; 0 fichier d'une couche qui nomme un service d'une autre.
- **SC-006**: Une spec au nom différent donne un rendu qui ne contient la chaîne `saas-b2b` que dans `.copier-answers.yml` : 0 occurrence ailleurs.
- **SC-007**: Chaque rendu porte un diagramme de contexte et un diagramme de conteneurs par cible choisie : 5 rendus sur 5, et chaque diagramme passe le test de structure.
- **SC-008**: Le catalogue complet passe son contrôle, avec 0 champ ouvert bloquant sur une option que le golden repo utilise, et le nombre de relectures par mois est écrit avec la première échéance.
- **SC-009**: La durée de la validation et celle de la génération du blueprint complet sont mesurées, écrites et rapportées au budget de 15 minutes. La cible de départ de la génération est de moins de 60 secondes, hypothèse à confirmer par la mesure.
- **SC-010**: 0 ressource cloud créée, 0 secret versionné, 0 appel à Copier avec la confiance accordée, sur toutes les exécutions de la CI de la phase.

## Assumptions

Les points ouverts du plan de phase 3 sont écrits ici comme des hypothèses, avec la
recommandation retenue, par [ARCHI] pour le DSI, le 2026-12-01. Lucas a délégué ces
choix au DSI : aucun `speckit-clarify` n'est passé. Chaque hypothèse est réversible, et
Lucas peut la reprendre à la GATE 3.

- **H1, le golden repo après la gate (2026-12-01)**. Il cesse d'être écrit à la main et devient le rendu du blueprint, régénéré et comparé par la CI (FR-015). Seul le blueprint s'édite. Recommandation retenue : oui, parce que deux copies à tenir feraient dériver l'une des deux. Contre-partie : un correctif urgent du golden repo passe par le blueprint, donc par une PR de plus.
- **H2, l'option auto-hébergée sur `gcp` (2026-12-01)**. Elle n'entre pas en phase 3. Le catalogue la décrit en `validation: not-covered` et `offered: false` quand elle existe ; la résolution la refuse (FR-006). La phase 4 la teste avec la matrice (principe I, R-43). Recommandation retenue : non en phase 3. Le champ `self-hosted` existe dans le schéma de la spec, pour que l'entretien de la phase 5 l'écrive sans nouvelle version.
- **H3, publication du blueprint (2026-12-01)**. Un `copier.yml` à la racine du dépôt de CELIAN avec `_subdirectory: blueprints/saas-b2b`, sans second dépôt. Le code de Copier 9.19.1 lit `_subdirectory` dans le `copier.yml` de la racine du clone, et n'a aucune syntaxe d'adresse avec sous-chemin (lu dans `copier/_main.py` et `copier/_template.py` au tag v9.19.1, le 2026-12-01). Recommandation retenue : sous-dossier d'abord ; un dépôt séparé seulement si l'essai de l'étape 2 échoue.
- **H4, le sens de « passe sa CI » (2026-12-01)**. Les jobs du golden repo sans cloud (statique, tests unitaires, `e2e-lite` sur kind, scan des images), lancés sur le dépôt rendu dans la CI de CELIAN. Aucun dépôt GitHub généré n'est créé. Recommandation retenue : cette lecture, qui tient le principe X et reste dans le rythme de livraison.
- **H5, nom du champ de version (2026-12-01)**. `schema_version`, comme le catalogue. L'ADR-001 laissait le nom à la phase 3. Recommandation retenue : le même nom que `schema/catalog-entry.schema.json`, pour qu'un seul mot désigne la même chose.
- **H6, noms abstraits (2026-12-01)**. `database: postgres` et `cache: redis`, suivant la condition 2 de l'ADR-001 (noms des types de Score) ; `redis` nomme le besoin, et `valkey` le produit du catalogue. `gateway: gateway-api` et `secrets: kubernetes-secret` complètent la liste. Recommandation retenue : ces quatre valeurs, une par brique que la spec déclare.
- **H7, briques déclarées et briques déduites (2026-12-01)**. La spec déclare `database`, `cache`, `gateway` et `secrets`. Le cluster, le GitOps, l'identité, le courrier de test et le miroir en découlent de la cible et du profil : le profil `standard` ajoute le GitOps, l'identité et le courrier de test au profil `lite` (PRD, US-005). `gateway` et `secrets` restent `declared_by: spec`, ce que l'ADR-005 et l'ADR-007 laissaient à la phase 3. `identity` passe de `declared_by: spec` à `declared_by: target` : l'ADR-013 la voyait déclarée par la spec, mais le golden repo la lie au profil, et sa couche `gcp` n'en construit rien. Recommandation retenue : déduire. Le DSI confirme, parce que cela corrige une ligne de l'ADR-013.
- **H8, la combinaison `gcp` seule et le profil (2026-12-01)**. Le profil ne vaut que pour `local` : une spec sans cible `local` n'en porte pas. Les combinaisons de la génération croisée sont donc cinq, pas six. Recommandation retenue : cinq.
- **H9, la règle « aucun nom de service dans la spec » (2026-12-01)**. Elle porte sur les valeurs des champs de brique, fermées par énumération, et sur toute clé : un nom de service y est refusé. Les champs de texte libre (description, raison) peuvent mentionner un produit, sans effet sur la génération. Le test d'US-003 le dit en toutes lettres. Recommandation retenue : cette lecture, parce qu'une raison honnête cite souvent le produit qu'elle écarte.
- **H10, le schéma C4 en Mermaid (2026-12-01)**. GitHub rend les blocs `mermaid` des fichiers Markdown (<https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams>, lu le 2026-12-01) ; la page ne nomme ni la version de Mermaid ni le type C4. La documentation de Mermaid décrit `C4Context` et `C4Container` (<https://mermaid.js.org/syntax/c4.html>, lue le 2026-12-01 ; son source `packages/mermaid/src/docs/syntax/c4.md`, lu le même jour par l'API de GitHub, ne porte aucun avertissement d'instabilité, et dit que la mise en page n'est pas automatique). Que la version de Mermaid de GitHub les comprenne n'est pas vérifié. Recommandation retenue : écrire `C4Context` et `C4Container`, tester leur structure en CI, et faire confirmer l'affichage par Lucas sur GitHub. Si GitHub ne les affiche pas, le repli est un `flowchart` qui suit les conventions C4, sans changer le contenu. Ce que la CI ne prouve pas est écrit dans la demande de relecture, pas passé sous silence.
- **H11, la prise en charge de Python (2026-12-01)**. Version minimale de Python 3.12, valeur proposée par l'ADR-003 (condition 2) ; [DEV] la confirme à l'étape 1 (T001) après avoir lu la version de macOS et des distributions visées. Les dépendances se figent par un verrou à empreintes, produit par un outil qui n'est pas un prérequis de l'utilisateur.
- **H12, la mise à jour (2026-12-01)**. La commande `update`, la matrice complète et la mise à jour de N à N+1 sont en phase 4 et 5. Le fichier de réponses de Copier enregistre `_commit` par `git describe` et non par le SHA demandé (`copier/_template.py`, tag v9.19.1, lu le 2026-12-01) : l'écart avec la condition 4 de l'ADR-002 se mesure par un essai de l'étape 2, et sa conséquence pour `update` est une question de la phase 4.
- **H13, la mesure de génération (2026-12-01)**. Le seuil de 60 secondes de SC-009 est une hypothèse, pas une mesure : l'ADR-002 a mesuré 0,48 s sur un gabarit de quatre fichiers, et le golden repo en compte 718. L'étape 14 le mesure et le corrige.
- **H14, les champs ouverts du catalogue (2026-12-01)**. Le plan de phase 3 écrit que la résolution refuse une entrée à `pending`, lecture de `catalog/README.md` (« aucun blueprint ne peut encore s'en servir »). Le catalogue d'aujourd'hui rend cette lecture intenable : dix champs ouverts se répartissent sur quatre cibles : `gateway` sur `gcp` (1, la classe GKE), `gitops` sur `local` (2, dont ce que lit Flux, suspendu par décision de Lucas du 2026-11-21) et sur `gcp` (4, dont l'API de la fonction de flotte), et `secrets` sur `gcp` (3, dont la région du secret) ; le contrôle du catalogue les liste en avertissement aujourd'hui, et le golden repo, qui les utilise, ne se génèrerait pas. Les entrées de l'étape 5a en porteraient d'autres (ADR-013 à ADR-015). Recommandation retenue : chaque champ ouvert dit s'il bloque l'usage de l'option (`blocking`, vrai par défaut) ; la résolution refuse une option qui en a un bloquant, et liste les autres en avertissement ; la tâche T033 fait relire chaque champ ouvert existant par son porteur, qui dit s'il bloque. Contre-partie : une lecture moins stricte du principe IV, donc une décision du DSI et de Lucas, écrite dans l'ADR-022. Sans elle, le golden repo ne se rend pas.
- **H15, la traçabilité du dépôt rendu (2026-12-01)**. ENF-06 veut les versions de la spec, du blueprint et du catalogue dans le dépôt. La spec y est copiée telle quelle, octet pour octet, pour que le golden repo reste stable. La version du blueprint et les options résolues vont dans `celian.lock.yaml`, qui dépend du commit du blueprint comme `.copier-answers.yml` : les deux sont exclus de la comparaison du golden repo et ne sont pas versionnés dans `golden/saas-b2b/`. Recommandation retenue : ce partage.
- Les tests de la CLI et de Copier se lancent par `pre-commit` et par la CI, jamais par un interpréteur à la main (consigne du `CLAUDE.md`). Aucun cloud, aucun compte, aucun secret n'entrent dans la phase.
- Sont hors de cette spec : la matrice de validation complète, `copier update` et la commande de mise à jour (phase 4), le plugin, l'entretien, les ADR et les textes que l'agent écrit (phase 5), AWS, Azure, on-prem, les blueprints data.
