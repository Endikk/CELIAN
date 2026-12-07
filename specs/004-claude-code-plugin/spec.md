# Feature Specification: plugin Claude Code, de l'entretien au dépôt validé

**Feature Branch**: `docs/spec-004-plugin`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Phase 5 de CELIAN, après la GATE 4 du 2026-12-05 (Lucas : « pas besoin de présentation, vas-y fait »). Le produit prend la forme d'un plugin Claude Code, fait de skills et de sous-agents, qui pilote la CLI Python. Skills : entretien guidé, génération, validation, rédaction des ADR. Boucle : en cas d'échec de validation, l'agent corrige et relance. GATE 5 : un projet généré de bout en bout via l'entretien. Récits du PRD couverts : US-001, US-002, US-003, US-004, US-007, US-010, US-011, US-013, US-014. Hors phase : l'acceptation par une personne extérieure et la démo (phase 6), AWS, Azure, on-prem, blueprints data."

La CLI sait déjà valider une spec, générer un dépôt et le mettre à jour (specs
002 et 003). Aujourd'hui, la spec s'écrit à la main. La phase 5 ajoute ce qui
manque au parcours du PRD (section 3) : une commande d'entrée dans Claude Code,
un entretien d'une dizaine de questions qui écrit la spec, la génération, la
validation avec une boucle de correction bornée, et les ADR que l'agent écrit
pour chaque choix de l'entretien.

Le critère d'acceptation du MVP borne le tout (PRD, section 7) : moins de
15 minutes entre la commande d'entrée et un dépôt validé, démarré en profil
standard par `task up`, couche GCP validée sans compte, CI du premier push
verte.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Lancer CELIAN et vérifier les prérequis (Priority: P1)

Un tech lead a installé le plugin et la CLI. Il lance la commande d'entrée dans
Claude Code. CELIAN vérifie les outils du poste avant toute question. S'il en
manque un, CELIAN le nomme, renvoie vers sa documentation officielle et
s'arrête.

**Why this priority**: c'est le départ du chronomètre du critère du MVP
(PRD, section 7), et l'entretien ne doit pas commencer pour échouer à la
génération (US-001).

**Independent Test**: lancer la commande sur un poste où un outil manque, puis
sur un poste conforme.

**Acceptance Scenarios**:

1. **Given** un poste où un prérequis manque, **When** le tech lead lance la commande d'entrée, **Then** CELIAN nomme l'outil, donne le lien de son installation officielle et ne pose aucune question.
2. **Given** un poste conforme, **When** il lance la commande, **Then** l'entretien démarre sans autre action.
3. **Given** la liste des prérequis du README de CELIAN, **When** les tests tournent, **Then** un test vérifie qu'elle est la même que celle que la commande contrôle.

---

### User Story 2 - Répondre à l'entretien et obtenir une spec validée (Priority: P1)

Le tech lead répond à une dizaine de questions sur son projet. Chacune propose
une valeur par défaut et dit en une phrase ce que la réponse change. Sur GCP,
l'entretien pose une fois les critères qui décident du mode d'hébergement de
chaque brique. CELIAN écrit la spec, la valide et la montre. Le tech lead peut
changer une réponse sans recommencer.

**Why this priority**: sans entretien, la spec s'écrit à la main et le
critère du MVP (« répond à une dizaine de questions ») ne tient pas (US-002,
US-003, US-013).

**Independent Test**: dérouler l'entretien avec les réponses par défaut, puis
avec des réponses données d'avance, et comparer la spec écrite à celle
attendue.

**Acceptance Scenarios**:

1. **Given** l'entretien par défaut, **When** le tech lead accepte chaque valeur proposée, **Then** il répond à douze questions au plus, et la spec écrite passe `celian validate`.
2. **Given** une question, **When** elle s'affiche, **Then** elle porte une valeur par défaut et une phrase sur ce que la réponse change.
3. **Given** la liste des questions, **When** elle est relue, **Then** aucune ne demande un secret (mot de passe, jeton, clé), et un test le vérifie.
4. **Given** une cible GCP, **When** l'entretien pose les critères d'hébergement, **Then** la spec porte, pour chaque brique à plusieurs options couvertes, le mode retenu et sa raison en une phrase ; une brique à une seule option couverte ne pose aucune question (au MVP, c'est le cas de toutes, FR-006).
5. **Given** une spec montrée, **When** le tech lead change une réponse, **Then** seule cette réponse et ce qui en dépend changent, sans recommencer l'entretien.
6. **Given** une demande hors MVP (AWS, Azure, on-prem, cloud souverain, blueprint data, IoT, mobile), **When** elle arrive dans l'entretien, **Then** CELIAN dit que le MVP ne la couvre pas et propose ce qui est disponible.

---

### User Story 3 - Générer, valider et corriger en boucle (Priority: P1)

CELIAN génère le dépôt depuis la spec, puis lance les vérifications : contrôles
statiques, validation de la couche GCP sans compte, tests et démarrage local.
En cas d'échec, l'agent reçoit la sortie, corrige ce qu'il a écrit et relance
toutes les vérifications, dans une limite de tentatives. Au-delà, CELIAN
s'arrête et dit ce qui échoue et ce qui a été tenté.

**Why this priority**: c'est la GATE 5 (« un projet généré de bout en bout via
l'entretien ») et le cœur d'US-007 : aucun dépôt n'est livré avec une
vérification en échec.

**Independent Test**: générer depuis une spec d'exemple, injecter un défaut
dans un texte écrit par l'agent, et vérifier que la boucle le corrige ; puis
injecter un défaut dans un fichier du blueprint et vérifier qu'il remonte comme
défaut du blueprint, sans correction.

**Acceptance Scenarios**:

1. **Given** une spec validée, **When** la génération et la validation tournent, **Then** chaque vérification rend un résultat lisible, et le dépôt n'est annoncé prêt que si toutes passent.
2. **Given** un échec dans un fichier que l'agent a écrit, **When** la boucle tourne, **Then** l'agent corrige ce fichier et relance toutes les vérifications.
3. **Given** un échec dans un fichier issu du blueprint, **When** la boucle tourne, **Then** CELIAN le signale comme défaut du blueprint et ne modifie pas le fichier.
4. **Given** la limite de tentatives atteinte, **When** une vérification échoue encore, **Then** CELIAN s'arrête, liste ce qui échoue et ce qui a été tenté, et n'annonce pas le dépôt comme livré.
5. **Given** la configuration des vérifications avant la boucle, **When** la boucle se termine, **Then** un test montre qu'aucune vérification ni aucun test n'a été désactivé.

---

### User Story 4 - Trouver un ADR pour chaque choix (Priority: P2)

Le tech lead d'une ESN doit défendre l'architecture devant son client. Le dépôt
généré contient un ADR pour chaque réponse de l'entretien qui modifie
l'architecture, et un pour chaque choix d'hébergement. L'agent les écrit depuis
la spec et le catalogue, sans inventer de raison.

**Why this priority**: c'est la part du dépôt que seul l'agent écrit (US-010,
US-014) ; le reste vient du blueprint.

**Independent Test**: générer depuis une spec qui fait des choix d'hébergement
mixtes, puis vérifier le lien entre chaque champ concerné de la spec et un ADR,
dans les deux sens.

**Acceptance Scenarios**:

1. **Given** un champ de la spec qui modifie l'architecture, **When** le dépôt est généré, **Then** un ADR en donne le contexte, la décision, les options écartées et les conséquences.
2. **Given** une brique dotée d'un mode d'hébergement, **When** l'ADR est écrit, **Then** il reprend la raison de l'entretien et cite, pour chaque techno du catalogue, sa licence ou son fournisseur, sa gouvernance, sa date de vérification et sa source.
3. **Given** la spec et les ADR, **When** le test de correspondance tourne, **Then** chaque champ concerné renvoie vers un ADR, et chaque ADR vers un champ.

---

### User Story 5 - Recevoir le dépôt prêt à pousser (Priority: P2)

Le dépôt validé reçoit un premier commit conforme aux conventions du projet.
CELIAN crée le dépôt GitHub distant avec les droits du tech lead, puis pousse,
seulement après sa confirmation (question Q3 du PRD) ; la CI y tourne. Pour
GCP, CELIAN montre la marche à suivre et les ressources payantes, sans rien
appliquer.

**Why this priority**: le critère du MVP compte la CI du premier push ; la
livraison ne doit jamais publier ni dépenser sans accord explicite
(principe X).

**Independent Test**: livrer vers un dépôt de test confirmé, vérifier le
message du premier commit et que rien ne part sans confirmation.

**Acceptance Scenarios**:

1. **Given** un dépôt validé, **When** CELIAN prépare la livraison, **Then** le premier commit suit les Conventional Commits et passe les hooks du projet.
2. **Given** un nom de dépôt proposé, **When** le tech lead ne confirme pas, **Then** CELIAN ne crée rien, ne pousse rien, garde le commit en local et dit comment pousser.
3. **Given** un nom de dépôt confirmé, **When** CELIAN crée le dépôt et pousse, **Then** il le fait avec les droits du tech lead, sans en demander d'autres, et la CI du premier push tourne.
4. **Given** une cible GCP, **When** la livraison se termine, **Then** CELIAN renvoie au guide de `gcp/` et liste les ressources payantes, sans lancer de commande cloud.

---

### User Story 6 - Mettre à jour un projet depuis le plugin (Priority: P3)

Le tech lead lance la mise à jour de son projet depuis Claude Code. CELIAN
appelle `celian update`, lui montre les conflits fichier par fichier, et
relance les vérifications après sa résolution.

**Why this priority**: la commande existe depuis la phase 4 ; le plugin
l'expose dans le même parcours (US-011).

**Independent Test**: mettre à jour un projet de test d'un commit du blueprint
au suivant, avec et sans conflit.

**Acceptance Scenarios**:

1. **Given** un projet propre, **When** la mise à jour est lancée depuis le plugin, **Then** CELIAN montre le résultat de `celian update`, et relance les vérifications quand il n'y a pas de conflit.
2. **Given** un conflit (code 3), **When** la mise à jour se termine, **Then** CELIAN liste chaque fichier en conflit et ne relance les vérifications qu'une fois les conflits résolus.

---

### Edge Cases

- Le tech lead quitte l'entretien au milieu : ses réponses restent dans un fichier du dossier de travail, et la reprise ne repose que les questions sans réponse.
- Une réponse rend une autre caduque (passer de « PC et GCP » à « PC seul ») : les questions GCP disparaissent et leurs réponses sont retirées de la spec.
- Le dossier de génération existe déjà et n'est pas vide : CELIAN refuse et propose un autre dossier, sans rien écraser.
- Le démarrage local échoue faute de mémoire du moteur de conteneurs : l'échec le dit, comme `task up` le fait déjà, et ne passe pas pour un défaut à corriger par l'agent.
- La boucle de correction tourne en rond sur le même défaut : la limite de tentatives l'arrête.
- Le premier push échoue (droits, nom du dépôt) : CELIAN le dit et garde le commit en local.
- Une version de Claude Code trop ancienne pour le plugin : la commande le dit au lancement.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Le produit DOIT s'installer comme un plugin Claude Code (skills et sous-agents) qui pilote la CLI de CELIAN. La forme de distribution se fixe au plan.
- **FR-002**: La commande d'entrée DOIT vérifier les prérequis du poste avant toute question, nommer l'outil manquant avec son lien d'installation officielle, et s'arrêter (US-001). Un test DOIT comparer cette liste à celle du README.
- **FR-003**: Les questions de l'entretien DOIVENT être décrites comme des données versionnées (question, valeur par défaut, effet de la réponse, champ de la spec visé, condition d'affichage), lues par le plugin et par la CLI. Le parcours par défaut DOIT tenir en douze questions au plus.
- **FR-004**: Aucune question ne DOIT demander un secret. Un test DOIT le vérifier sur les données des questions.
- **FR-005**: La traduction des réponses en spec DOIT être faite par la CLI, de façon déterministe et testée, et non par le modèle. La spec écrite DOIT passer `celian validate`.
- **FR-006**: Sur une cible GCP, l'entretien DOIT poser une fois les critères d'hébergement et en tirer, pour chaque brique à plusieurs options couvertes par la matrice, le mode et sa raison en une phrase (US-013). Une option non couverte ne DOIT jamais être proposée. Au MVP, aucune brique n'a deux options couvertes : les questions d'hébergement ne s'affichent pas, chaque brique reçoit le mode managé avec la raison « seule option couverte », et le chemin à plusieurs options se prouve avec un catalogue de test (décision de Lucas du 2026-12-05).
- **FR-007**: Le tech lead DOIT pouvoir changer une réponse avant la génération sans recommencer l'entretien ; les réponses rendues caduques DOIVENT être retirées.
- **FR-008**: Une demande hors MVP DOIT recevoir une réponse qui le dit et propose ce qui est disponible.
- **FR-009**: La génération DOIT passer par `celian generate`. La validation DOIT lancer les contrôles statiques du projet, la validation de la couche GCP sans compte, les tests et le démarrage local dans le profil du rendu (le critère des 15 minutes se mesure sur une spec en profil standard), et rendre un résultat lisible par vérification.
- **FR-010**: La boucle de correction DOIT se limiter aux fichiers que l'agent a écrits (ADR, textes propres au projet) et à la spec avec l'accord du tech lead. Un échec dans un fichier issu du blueprint DOIT remonter comme défaut du blueprint, sans correction.
- **FR-011**: La boucle DOIT s'arrêter après un nombre fixe de tentatives, fixé au plan, puis lister ce qui échoue et ce qui a été tenté. Aucun dépôt ne DOIT être annoncé comme livré avec une vérification en échec.
- **FR-012**: Un test DOIT montrer que la boucle ne désactive aucune vérification ni aucun test (comparaison de leur configuration avant et après).
- **FR-013**: L'agent DOIT écrire un ADR pour chaque champ de la spec qui modifie l'architecture, et pour chaque brique dotée d'un mode d'hébergement, depuis la spec et le catalogue, en reprenant la raison de l'entretien (US-010, US-014). La liste des champs concernés se fixe avec [ARCHI] au plan. Un test DOIT vérifier la correspondance dans les deux sens.
- **FR-014**: La livraison DOIT faire un premier commit conforme aux conventions du projet. CELIAN NE DOIT créer le dépôt GitHub distant et pousser qu'après la confirmation explicite du tech lead, avec ses seuls droits (question Q3 du PRD) ; sans confirmation, rien ne part.
- **FR-015**: Aucune commande ne DOIT créer de ressource cloud ni lancer un apply (principe X). Pour GCP, CELIAN DOIT renvoyer au guide de `gcp/` et lister les ressources payantes.
- **FR-016**: Le plugin DOIT exposer la mise à jour d'un projet par `celian update` et montrer ses conflits (US-011).
- **FR-017**: Les réponses de l'entretien DOIVENT être gardées dans le dossier de travail pour reprendre une session interrompue, sans aucun secret.
- **FR-018**: Le temps de chaque étape du parcours DOIT être mesuré et affiché, pour juger le critère des 15 minutes en phase 6.

### Key Entities *(include if feature involves data)*

- **Question** : un élément de l'entretien, avec son identifiant, son texte, sa valeur par défaut, l'effet de la réponse, le champ de la spec qu'elle remplit et sa condition d'affichage.
- **Réponses** : le fichier des réponses d'une session, d'où la CLI tire la spec ; sans secret.
- **Spec projet** : la spec v1 de la phase 3, source de vérité du projet.
- **Vérification** : un contrôle lancé sur le dépôt généré, avec son résultat et sa sortie.
- **Tentative** : un passage de la boucle de correction, avec les fichiers modifiés par l'agent.
- **ADR du projet** : un document que l'agent écrit, lié à un champ de la spec ou à une brique.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Avec les réponses par défaut, l'entretien tient en douze questions au plus, et la spec écrite passe la validation à chaque fois.
- **SC-002**: Sur une spec d'exemple pour chacune des cinq combinaisons, le parcours génère un dépôt dont toutes les vérifications passent, sans intervention.
- **SC-003**: Un défaut injecté dans un ADR est corrigé par la boucle ; un défaut injecté dans un fichier du blueprint est signalé comme défaut du blueprint et non corrigé.
- **SC-004**: La boucle s'arrête à la limite de tentatives, et aucun dépôt n'est annoncé livré avec une vérification en échec.
- **SC-005**: Chaque champ concerné de la spec renvoie vers un ADR, et chaque ADR vers un champ.
- **SC-006**: Aucune question ne demande un secret, aucun fichier de réponses n'en contient, et le scan de secrets du dépôt généré est vert.
- **SC-007**: Le temps de chaque étape est mesuré ; sur le poste de développement, au débit visé de 10 Mbit/s, le parcours de bout en bout est relevé et comparé aux 15 minutes du critère.
- **SC-008**: Aucune commande cloud ni aucun push sans confirmation pendant tout le parcours.

## Assumptions

- **H1, la forme du plugin**. Claude Code accepte un plugin fait de skills, de sous-agents et de commandes, distribué depuis une place de marché ; la forme exacte et la version minimale de Claude Code se lisent à leur documentation au plan.
- **H2, la CLI**. La CLI s'installe à côté du plugin ; le mode de distribution (paquet, `uv tool`, depuis le dépôt) se décide au plan avec [DEV].
- **H3, le modèle**. Le modèle mène la conversation et écrit les ADR ; tout ce qui doit être déterministe (traduction des réponses en spec, génération, vérifications, décision d'arrêt de la boucle) est fait par la CLI et testé.
- **H4, la limite de tentatives**. Un passage initial des vérifications, puis trois tentatives de correction au plus (décision du DSI au plan).
- **H5, le langage de l'API du blueprint**. Le BENCH-018 (.NET contre Python) peut changer le langage du blueprint. Le plugin n'en dépend pas : il pilote la CLI et lit les vérifications du projet généré.
- Sont hors de cette spec : l'acceptation par une personne extérieure et la démo (phase 6), une option auto-hébergée couverte sur GCP, la licence et la langue du projet généré dans la spec (décisions de Lucas du 2026-12-05), AWS, Azure, l'on-prem, les blueprints data.
