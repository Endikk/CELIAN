# Feature Specification: pipeline de validation blueprint et cible

**Feature Branch**: `docs/spec-003-validation-pipeline`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Phase 4 de CELIAN : pipeline de validation blueprint et cible (GATE 4 : matrice verte). Pour chaque combinaison blueprint x cible (local-lite, local-standard, both-lite, both-standard = golden, gcp-only), générer puis vérifier : contrôles statiques (tofu validate, conftest, kubeconform, tests du projet), et démarrage sur cluster local kind. Décisions de Lucas du 2026-12-03 : démarrage court (task up, puis santé des pods et de l'API) sur les rendus local-lite, local-standard et both-lite ; le e2e complet reste sur le golden ; gcp-only passe E16 (couche gcp sur kind) comme le golden. Un job CI qui regroupe les combinaisons de blueprint-matrix pour pouvoir l'exiger dans le ruleset (D22). Dettes de phase 3 à fermer : E14-11 (tests/scan/scan-images.sh et e27-pulled-images.sh rendus inutilement en gcp-only), _src_path de .copier-answers.yml qui garde le chemin local du blueprint (question 12 de la GATE 3), D6 (renvois à CELIAN dans le projet rendu). Premier passage réel de Renovate sur le blueprint, une fois l'app installée par Lucas après relecture SECU de ses droits. Hors périmètre : le catalogue (lot parallèle T033 à T043 de la spec 002), toute action cloud payante, tout identifiant GCP."

La phase 3 a livré le blueprint, la spec v1 et la CLI. Les cinq combinaisons de
cibles et de profils se génèrent et passent les contrôles statiques dans le job
`blueprint-matrix`. Seul le golden repo, rendu de `both-standard`, démarre sur un
cluster kind dans la CI (`e2e-lite`, `e2e-standard`, `gcp-on-kind`). La phase 4
étend la preuve du démarrage aux autres rendus, regroupe la matrice en un seul
verdict exigé sur `main`, et ferme ce que la phase 3 lui a laissé.

La mise à jour d'un projet de la version N du blueprint à N+1 entre aussi dans
cette phase. Le PRD (US-011) et l'ADR-002 (conditions 4 et 9, tableau des
principes) placent son épreuve dans la matrice de la phase 4. La spec 002 la
renvoyait ici (H12), comme le risque R-11. Le plan court présenté à Lucas le
2026-12-03 ne la nommait pas : elle est ajoutée ici, et signalée à Lucas.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Prouver que chaque combinaison démarre (Priority: P1)

La personne qui maintient CELIAN modifie le blueprint. Elle veut savoir, avant de
fusionner, que chaque combinaison rendue démarre encore, et pas seulement le
golden repo. La CI rend chaque combinaison, la démarre sur un cluster local
jetable, et dit laquelle échoue et pourquoi.

**Why this priority**: c'est la GATE 4 (« matrice verte ») et le cœur du brief
pour cette phase. Aujourd'hui, un fichier oublié dans un dossier conditionnel ne
se voit qu'au premier démarrage chez l'utilisateur.

**Independent Test**: casser exprès un fichier que seul le rendu `local-lite`
contient, et vérifier que la CI de la PR échoue sur cette combinaison et sur elle
seule.

**Acceptance Scenarios**:

1. **Given** les rendus `local-lite`, `local-standard` et `both-lite`, **When** la CI les démarre, **Then** chacun passe un démarrage court : la commande unique de démarrage du projet aboutit, chaque pod attendu est prêt, et l'API répond sur sa route de santé.
2. **Given** le rendu `gcp-only`, **When** la CI le vérifie, **Then** sa couche `gcp` est prouvée identique, fichier par fichier et aux valeurs de la spec près, à celle du golden repo, qui passe E16 sur kind (décision de Lucas du 2026-12-03, sur la recherche R1).
3. **Given** le golden repo (`both-standard`), **When** la CI tourne, **Then** il garde son test de bout en bout complet, sans changement de couverture.
4. **Given** un démarrage court qui échoue, **When** la personne lit la sortie, **Then** elle y trouve la combinaison, l'étape (démarrage, pod, route de santé) et le nom du pod ou de la route en cause.

---

### User Story 2 - Un seul verdict de matrice exigé sur `main` (Priority: P1)

La personne qui fusionne une PR ne veut pas lire quinze jobs. Un job unique
regroupe toutes les parties de la matrice et rend un verdict. Ce job est exigé
par le ruleset de `main`, si bien qu'une PR qui casse une seule combinaison ne
peut pas fusionner.

**Why this priority**: D22. Le dépôt n'exige jamais un job de matrice partie par
partie (`tests/ci/e2e-split-test.sh`). Sans verdict regroupé, la matrice reste
consultative.

**Independent Test**: un test du dépôt, sur le modèle de
`tests/ci/e2e-split-test.sh`, vérifie que le verdict regroupé échoue quand une
partie échoue, est annulée ou manque.

**Acceptance Scenarios**:

1. **Given** toutes les parties vertes, **When** le job de verdict tourne, **Then** il est vert.
2. **Given** une partie rouge, annulée ou absente, **When** le job de verdict tourne, **Then** il est rouge et nomme la partie.
3. **Given** une PR dont les parties de la matrice sont sautées, **When** le job de verdict tourne, **Then** il n'est vert que si le filtre des changements a conclu que la PR ne touche aucun fichier que la matrice vérifie, comme le fait `scripts/ci/e2e-verdict.sh` pour `e2e-lite` ; une partie sautée pour toute autre raison le rend rouge.
4. **Given** le fichier `.github/rulesets/main.json` à jour, **When** Lucas lance `scripts/github/apply-settings.sh`, **Then** le ruleset en ligne exige le verdict de la matrice, ce qu'un agent vérifie en comparant le ruleset en ligne au fichier.

---

### User Story 3 - Mettre à jour un projet de N à N+1 (Priority: P1)

Un tech lead a généré son projet avec la version N du blueprint, puis l'a modifié.
La version N+1 corrige le blueprint. Il lance la mise à jour par la CLI de CELIAN.
Ses modifications restent en place hors conflit, chaque conflit est listé fichier
par fichier, et les contrôles du projet repassent (US-011, US-007).

**Why this priority**: le « jour 2 » est un pilier de CELIAN (R-11). Un projet qui
ne reçoit pas les correctifs du blueprint vieillit sans son équipe. L'ADR-002 ne
vaut qu'avec les contrôles de ses conditions 4 et 9, que rien ne prouve encore.

**Independent Test**: dans la CI, générer un projet au commit N du blueprint, y
modifier un fichier du projet et un fichier resté au blueprint (`renovate.json`,
`Taskfile.yml` ou `.betterleaks.toml`, D3), le mettre à jour vers N+1, puis
comparer le résultat à ce que la spec attend.

**Acceptance Scenarios**:

1. **Given** un projet généré en N, propre au sens de Git, **When** la CLI le met à jour vers N+1, **Then** les changements du blueprint s'appliquent sans repasser par l'entretien, et les contrôles statiques du projet repassent.
2. **Given** une modification de l'équipe dans un fichier du projet que N+1 ne touche pas, **When** la mise à jour tourne, **Then** la modification est conservée.
3. **Given** une modification de l'équipe dans un fichier que N+1 change aussi, **When** la mise à jour tourne, **Then** la CLI liste le fichier en conflit, lu par Git et par la recherche des marqueurs, et rend un code de sortie d'échec, même si Copier rend 0 (ADR-002, condition 9).
4. **Given** un dépôt avec des changements non commités, **When** la mise à jour est demandée, **Then** la CLI refuse avant de rien écrire.
5. **Given** un `.copier-answers.yml` dont `_src_path` ne désigne pas le blueprint de CELIAN, ou dont `_commit` n'est pas un commit de ce blueprint, **When** la mise à jour est demandée, **Then** la CLI refuse et dit quel champ est en cause (ADR-002, condition 4).

---

### User Story 4 - Recevoir un projet sans renvoi mort ni fichier inutile (Priority: P2)

Le tech lead lit son projet rendu. Aucun lien ne pointe vers un fichier absent, et
aucun script n'appelle un script que son rendu ne contient pas. Le fichier de
réponses ne garde pas le chemin du poste qui a généré le projet.

**Why this priority**: ce sont trois dettes que la phase 3 a reportées (E14-11,
D6, question 12 de la GATE 3). Aucune ne casse un contrôle aujourd'hui, mais
chacune trompe la personne qui lit le projet.

**Independent Test**: sur les cinq rendus, un test liste chaque lien relatif et
chaque appel de script, et vérifie que la cible existe dans le rendu.

**Acceptance Scenarios**:

1. **Given** chacun des cinq rendus, **When** le test des appels tourne, **Then** aucun script rendu n'appelle un fichier absent du rendu, aucun ne lit une variable jamais affectée, et chaque script de `tests/scan/` a un appelant (E14-11, recherche R3).
2. **Given** chacun des cinq rendus, **When** le test des liens tourne, **Then** aucun lien relatif ne pointe vers un fichier absent du rendu ; un renvoi vers un document de CELIAN (ADR, spec, écart) pointe vers le dépôt public de CELIAN à un commit fixé, ou disparaît (D6).
3. **Given** un projet généré, **When** on lit son `.copier-answers.yml`, **Then** `_src_path` a la forme que la mise à jour accepte et ne contient aucun chemin du poste de génération.

---

### User Story 5 - Voir Renovate proposer une vraie mise à jour du blueprint (Priority: P3)

La personne qui maintient CELIAN veut que les images et les outils du blueprint
reçoivent leurs correctifs. Les motifs de `renovate.json` sont prouvés contre
`git ls-files`, mais Renovate n'a jamais tourné sur le dépôt : aucune issue ni PR
de Renovate n'y figure au 2026-12-03.

**Why this priority**: utile, mais pas une condition de la GATE 4. Le passage
demande d'abord une action de Lucas : installer l'app Renovate sur le dépôt, après
la relecture par [SECU] des droits qu'elle demande.

**Independent Test**: après l'installation, la première PR de Renovate sur un
fichier du blueprint est suivie jusqu'au bout.

**Acceptance Scenarios**:

1. **Given** les droits demandés par l'app Renovate, **When** [SECU] les relit, **Then** un verdict écrit dit si l'installation est acceptable, avec ses conditions.
2. **Given** l'app installée par Lucas, **When** Renovate ouvre sa première PR sur le blueprint, **Then** le golden se régénère dans cette PR et `golden-render` repasse au vert (D15).
3. **Given** le tableau de bord de Renovate, **When** une mise à jour attend une case à cocher, **Then** seul Lucas la coche, jamais un agent (ADR-016).

---

### Edge Cases

- Un runner manque de mémoire pour démarrer `local-standard` : l'échec doit le dire (pod évincé, mémoire), pas se faire passer pour une erreur du blueprint.
- Une partie de la matrice dépasse son délai : le verdict regroupé la compte comme un échec, avec son nom.
- Le blueprint N+1 supprime un fichier que l'équipe a modifié en N : Copier l'efface sans le signaler (recherche R2, lu dans son code). La CLI compare au contenu d'avant et le liste comme conflit, avec la commande qui le ramène.
- N et N+1 sont le même commit : la mise à jour ne change rien et le dit.
- `_commit` a la forme de `git describe` et non celle d'un SHA (E2-6) : la forme acceptée par le contrôle se décide au plan, sans affaiblir la condition 4.
- `_src_path` est un chemin local qui existe sur le poste, mais hors du clone de CELIAN : refus.
- La PR de Renovate touche un fichier conditionnel de Copier : les motifs de `renovate.json` le trouvent déjà (E14-10), mais le rendu du golden doit encore suivre.
- Une exception du scan de secrets couvre un fichier renommé : le scan de la PR passe et celui de `main` échoue après le squash (E14-14). Les renommages se vérifient contre `.betterleaks.toml` avant la fusion.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Chacune des cinq combinaisons DOIT continuer à se générer par la CLI et à passer les contrôles statiques de son rendu, comme dans la phase 3.
- **FR-002**: Les rendus `local-lite`, `local-standard` et `both-lite` DOIVENT passer un démarrage court sur un cluster kind jetable : la commande unique de démarrage aboutit, chaque pod attendu est prêt, l'API répond sur sa route de santé (décision de Lucas du 2026-12-03).
- **FR-003**: La couche `gcp` du rendu `gcp-only` DOIT être prouvée identique, fichier par fichier et aux valeurs de la spec près, à celle du golden repo, qui passe E16 sur kind. Le contrôle `gcp-on-kind` qui porte E16 DOIT être exigé par le ruleset (décision de Lucas du 2026-12-03 : preuve d'identité plutôt qu'E16 sur `gcp-only`).
- **FR-004**: La couche `gcp` de `both-lite` DOIT être prouvée identique de la même manière.
- **FR-005**: Le golden repo DOIT garder son test de bout en bout complet sur les deux profils et son contrôle `gcp-on-kind`.
- **FR-006**: Un job unique DOIT rendre le verdict de toute la matrice. Il échoue quand une partie échoue, est annulée, dépasse son délai ou manque, et nomme la partie. Un test du dépôt prouve ces cas, sur le modèle de `tests/ci/e2e-split-test.sh`.
- **FR-007**: Le fichier `.github/rulesets/main.json` DOIT exiger ce verdict. Lucas applique le fichier avec `scripts/github/apply-settings.sh` ; un agent compare ensuite le ruleset en ligne au fichier.
- **FR-008**: La CLI DOIT offrir une commande de mise à jour d'un projet généré. Elle refuse un dépôt avec des changements non commités, un `_src_path` qui ne désigne pas le blueprint de CELIAN et un `_commit` qui n'est pas un commit de ce blueprint. Elle n'accorde jamais de confiance au gabarit (ADR-002, conditions 4, 5 et 7).
- **FR-009**: Après une mise à jour, la CLI DOIT lister les fichiers en conflit, lus par Git et par la recherche des marqueurs de conflit, ainsi que les fichiers modifiés par l'équipe que N+1 supprime. S'il en reste, elle rend un code de sortie propre à ce cas, distinct d'un refus, quel que soit le code de sortie de Copier (ADR-002, condition 9).
- **FR-010**: La CI DOIT rejouer une mise à jour de N à N+1 sur un projet généré puis modifié : au moins un fichier du projet et un fichier resté au blueprint (D3). Elle vérifie la conservation hors conflit, la liste des conflits et les contrôles statiques après la mise à jour.
- **FR-011**: Le `_src_path` écrit dans un projet généré DOIT avoir la forme que la mise à jour accepte, et ne contenir aucun chemin du poste de génération (question 12 de la GATE 3).
- **FR-012**: Dans aucun des cinq rendus, un script ne DOIT appeler un fichier absent du rendu, lire une variable jamais affectée, ni rester sans appelant dans `tests/scan/` (E14-11). Un test le vérifie sur chaque rendu.
- **FR-013**: Dans aucun des cinq rendus, un lien relatif ne DOIT pointer vers un fichier absent. Un renvoi vers un document de CELIAN pointe vers le dépôt public à un commit fixé, ou disparaît (D6). Un test le vérifie sur chaque rendu.
- **FR-014**: L'installation de l'app Renovate DOIT être précédée d'un verdict écrit de [SECU] sur les droits qu'elle demande. Lucas l'installe lui-même, et lui seul coche le tableau de bord (ADR-016).
- **FR-015**: Chaque échec de la matrice DOIT nommer la combinaison, le contrôle et le fichier, le pod ou la route en cause.
- **FR-016**: Aucune partie de cette phase ne DOIT créer de ressource cloud, demander un identifiant GCP, ni utiliser une machine payante (constitution, principe X).
- **FR-017**: Un projet rendu en profil `lite` DOIT démarrer en `lite` quelle que soit la mémoire du poste, et chacune de ses commandes de tâche ne DOIT appeler que des scripts présents dans son rendu. Aujourd'hui, au-delà de 3584 Mio déclarés, il choisit `standard` et appelle un script que son rendu ne contient pas (recherches R1 et R3, vérifié par le DSI dans `preflight-checks.sh`).

### Key Entities *(include if feature involves data)*

- **Combinaison** : un couple de cibles (`local`, `gcp` ou les deux) et de profil (`lite`, `standard`), désigné par un exemple de spec de `schema/examples/valid/`. Cinq combinaisons, dont le golden repo.
- **Contrôle** : une vérification rejouée sur un rendu : statique, démarrage court, E16, bout en bout complet, mise à jour de N à N+1.
- **Partie de la matrice** : l'exécution d'un contrôle sur une combinaison, avec son propre résultat dans la CI.
- **Verdict de la matrice** : le résultat unique qui regroupe toutes les parties et que le ruleset exige.
- **Version du blueprint** : un commit du dépôt de CELIAN qui porte `blueprints/saas-b2b/`. N et N+1 en sont deux.
- **Fichier de réponses** : `.copier-answers.yml` du projet généré, avec `_src_path`, `_commit` et les réponses de l'entretien.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Sur `main`, le verdict de la matrice est vert, et il couvre les cinq combinaisons : statique pour les cinq, démarrage court pour trois, preuve d'identité de la couche `gcp` pour `both-lite` et `gcp-only`, épreuve de mise à jour. Les contrôles du golden repo exigés à côté (`e2e-lite`, `e2e-standard`, `gcp-on-kind`) sont verts aussi. C'est la condition de la GATE 4.
- **SC-002**: Le ruleset en ligne de `main` exige le verdict de la matrice, et il est identique au fichier du dépôt sur la liste des contrôles exigés.
- **SC-003**: Un défaut injecté dans un seul fichier conditionnel fait échouer la matrice sur la combinaison qui le contient. Le test des cas du verdict passe : partie rouge, annulée, absente.
- **SC-004**: Dans l'épreuve de mise à jour de N à N+1, aucune modification de l'équipe hors conflit n'est perdue, chaque conflit est listé, et les contrôles statiques repassent.
- **SC-005**: Les cas de refus de la mise à jour (dépôt sale, `_src_path` étranger, `_commit` étranger) sont tous refusés par des tests, avec le champ en cause nommé.
- **SC-006**: Dans les cinq rendus, aucun lien relatif mort et aucun appel à un script absent.
- **SC-007**: La durée du verdict de la matrice est mesurée sur trois runs de la CI et consignée, partie par partie. Le plan fixe la cible après la première mesure, sans chiffre posé d'avance.
- **SC-008**: Si Lucas installe l'app Renovate, au moins une PR de Renovate sur le blueprint est menée au bout, fusionnée ou refusée avec sa raison, golden régénéré.
- **SC-009**: Aucune ressource cloud créée, aucun identifiant GCP sur le poste ni dans la CI, scan de secrets de tout l'historique vert.

## Assumptions

- **H1, les runners**. Le démarrage court tourne sur les mêmes runners standard de GitHub que les jobs `e2e-lite-part` et `e2e-standard-part` du golden repo, qui démarrent déjà kind avec les deux profils. Aucune machine payante n'est ajoutée.
- **H2, N et N+1**. N et N+1 sont deux commits du dépôt de CELIAN, par exemple la base de la PR et sa tête. L'épreuve ne demande pas de publier le blueprint. Le choix exact se fait au plan, avec la forme acceptée de `_commit` (E2-6) et de `_src_path` (ADR-020).
- **H3, la couche `gcp` de `both-lite` et de `gcp-only`**. Aucune expression de la couche `gcp` ni de `k8s/` ne lit `profile`, et les noms conditionnels ne testent que les cibles (recherche R1, lu et non exécuté). Les deux couches sont donc attendues identiques à celle du golden repo, aux valeurs de la spec près, ce que FR-003 et FR-004 vérifient au lieu de le supposer.
- **H4, Renovate**. Si Lucas n'installe pas l'app, US5 et SC-008 restent ouverts sans bloquer la GATE 4.
- Le catalogue (T033, T041, T042 et T043 de la spec 002) avance en lot parallèle, hors de cette spec (décision de Lucas du 2026-12-03).
- Sont hors de cette spec : la boucle de correction par l'agent et le nombre de tentatives (US-007, phase 5), l'entretien et le plugin (phase 5), le workflow planifié de mise à jour dans le projet généré (question de [FINOPS] dans l'ADR-002), AWS, Azure et l'on-prem.
