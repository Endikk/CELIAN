# Feuille de route

Mise à jour le 09/12/2026, phase 5 en cours, lots A à C après le hook de l'entretien. Le
DSI tient ce fichier à jour à la fin de chaque session.

## Phase en cours : 5, plugin Claude Code

GATE 4 passée le 05/12/2026 (voir « GATE 4, passée le 05/12/2026 » plus bas).
Lucas lance la phase 5 sans présentation du plan court (« pas besoin de
présentation, vas-y fait »). Spécification :
[specs/004-claude-code-plugin/spec.md](specs/004-claude-code-plugin/spec.md),
plan, recherche, contrat et tâches T001 à T022.

Décisions de Lucas du 05/12/2026 : l'API du blueprint reste en ASP.NET
Core 10 (BENCH-018, ADR-024) ; au MVP, une seule option d'hébergement couverte
par brique, le service managé ; licence et langue du projet généré hors MVP ;
critère du parcours à 15 minutes au plus.

### Premier lot de la phase 5, 05/12 au 07/12/2026

Fait, dans la branche `docs/spec-004-plugin`, une PR :

- étape 29 : la CI du projet généré passe au premier push (Betterleaks
  installé), rejouée par la matrice sur les cinq combinaisons ;
- étapes 30 à 34 : `celian doctor`, `answers`, `adr-write`, `adr-check`,
  `check` (boucle bornée à trois corrections, liste fermée de commandes
  validée par [SECU]) et `commit` ;
- étape 35 : le plugin (`plugin/`, place de marché à la racine,
  `bin/celian`, skills `start`, `check`, `deliver`, `update`, README) ;
- étape 36 : essai chronométré de la CLI seule. Sur `gcp-only`, de
  l'entretien au premier commit, 171 à 192 s sur ce poste, caches chauds,
  sans le temps humain ni `task up`. Une partie `matrix-trial` le rejoue en CI
  sur les cinq combinaisons. L'essai a trouvé un défaut du blueprint (ligne
  vide finale en trop dans trois modèles), corrigé ;
- étape 37 : relecture [SECU] du lot. Aucun secret, rien ne bloque. S37-1
  (réponse d'entretien passée par une ligne de shell), S37-2
  (`.git/commondir`) et S37-3 (limite de la zone de l'agent) sont corrigés
  dans ce lot.

PR #159, fusionnée le 07/12/2026 (a1398a6). La matrice, avec les parties
`matrix-trial`, tient en 14 min 29 s, sous la cible de 15 minutes, avec peu de
marge (E38-2).

### Deuxième lot de la phase 5, 07/12/2026

Les suites de la relecture [SECU], S37-4 à S37-12, dans la branche
`fix/p5-secu-followups`, une PR. Les réponses libres de l'entretien passent
par un here-document dont le délimiteur est tiré au hasard à chaque question
(S37-9), le login GitHub suit la règle de RS-15 (S37-10), une entrée vide est
refusée (S37-11), et l'essai en CI joue le même chemin que le skill (S37-12).
La CLI n'écrit plus à travers un lien (S37-4), le lanceur s'arrête sur un
fichier ignoré du clone (S37-5), `doctor` cherche sur le `PATH` nettoyé
(S37-6), une reprise montre les réponses déjà données (S37-7), et un test
garde les Taskfiles sans empreinte (S37-8). PR #160, fusionnée le 07/12/2026.

### Lots 3 et 4 de la phase 5, 07/12/2026

Lot 3, PR #162 (S39-1 à S39-5) : chaque réponse tenue à la forme de son champ,
et le texte du tech lead ne passe plus par le shell (`--set-file`, lu par la
CLI). Lot 4 (S40-1 à S40-6, étape 41) : les fichiers de réponse vivent dans
`.celian-answer-files/`, à côté de `celian-answers.yaml`, et non plus sous
`~/.claude/` ; le lanceur passe de `plugin/bin/` à `plugin/scripts/celian`,
appelé par `bash`, ce qui fait passer `claude plugin validate --strict`.
Marketplaces wshobson et HashiCorp figées par `ref` (PR #161, R-02).

Règle du DSI depuis le 07/12 : un constat [SECU] ne bloque une PR que s'il est
de gravité moyenne ou plus ; le reste va au reliquat, après la GATE 5.

Décisions du DSI, détaillées dans les écarts de
[tasks.md](specs/004-claude-code-plugin/tasks.md) : `check` lance toujours
`adr-check` en premier (E33-16, E33-19) ; le premier commit passe par les
hooks du projet, message prouvé contre le vrai commitlint (E34-2) ; le plugin
ne démarre pas tant que `plugin/celian.pin` vaut `unreleased` (E35-1).

Lot 4 : PR #164, fusionnée le 07/12/2026 (79ef8cd). Plugin en version 0.1.0,
`plugin/celian.pin` sur ce commit : relecture [SECU] du lot 4 (étape 42), rien
ne bloque ; reliquat S41-1 à S41-4 après la GATE 5.

Lot 5 (étape 43) : les cinq défauts du premier passage de T022, le
07/12/2026 (cible GCP seule, 7 min 17 s hors outils). `doctor` donne une seule
ligne `install:` qui lance le script du projet, versions figées et SHA-256
vérifiés ; un outil de mauvaise version rend le code 2 `wrong_tool` ; titres
d'ADR, règle des champs libres dite en clair, rappel `resumed:` au premier
appel seulement. PR #166, fusionnée le 07/12/2026 (1f669375). Relecture
[SECU] (étape 44) : S43-1, moyen, fermé dans le lot ; reliquat S43-5 à S43-7,
S44-1 et S44-2 après la GATE 5.

Lot 6, rangement et CI (08/12/2026) : CLI dans `apps/cli/`, plugin 0.1.2 dans
`apps/plugin/`, lanceur qui prend `apps/cli` puis `cli` (pin 1f669375). Un push
sur `main` ne lance plus que release-please et le scan des secrets ; ci, golden
et matrice tournent sur chaque PR, chaque nuit à 02:41 UTC et à la demande. La
matrice passe à `strategy.matrix` (1007 à 420 lignes), noms exigés inchangés.
Relecture [SECU] (étape 45) : S45-1, moyen, fermé dans le lot, le contrôle
`blueprint-matrix` exige aussi par l'API les 19 jobs de la matrice en
`success` ; S45-2 et S45-3 fermés. S45-4, revue le 09/12/2026 (étape 56) :
la PR du pin porte l'étiquette `ci:full`, qui lui fait jouer toute la CI,
matrice de 21 jobs comprise, et son résultat vert est noté dans la PR.
L'étiquette remplace le `workflow_dispatch` sur le SHA visé, que le jeton des
agents ne peut pas lancer (E49-1).

Lot 8, version web locale (08/12/2026, décision de Lucas) : `celian web` sert
le parcours du plugin dans une page sur 127.0.0.1, sans API Claude, plugin
inchangé. Jeton par lancement, contrôle du `Host`, CSP stricte. Le texte des
ADR vient de règles (`adr_draft.py`), les conseils de
`apps/web/recommendations.yaml`. Pas de dépôt GitHub créé : commit local, et
les commandes d'envoi s'affichent. Relecture [SECU] du 08/12 : rien ne bloque ;
S46-1 à S46-6 corrigés dans le lot (code à usage unique dans l'adresse à la
place du jeton, navigateur ouvert à côté du serveur, generate refusé pendant
un check, `isdecimal`, `RecursionError` et `timeout`, test de `OPTIONS`).
Page ouverte par le DSI dans un navigateur sans tête : aucune erreur de
console, 375 px propre, adresse réutilisée refusée. Constitution 2.1.0 :
l'interface web locale entre dans le MVP.

### Lot 7, OpenTofu rangé, 08/12/2026

`gcp/tofu/` devient la racine `gcp/envs/prod/` et sept modules sous `gcp/modules/`.
Nommage `<projet>-<env>-<brique>` et labels obligatoires, tenus par `tofu_conventions`.
`moved.tf` garde les adresses, mais un nom changé remplace l'objet d'un état
appliqué. Décision du DSI du 08/12/2026 : les nouveaux noms sont gardés, aucun
projet généré n'a encore été appliqué sur un GCP réel ; le gcp/README.md du
projet interdit d'appliquer ce plan sur un état existant (E47-1).

### Hook de l'entretien et lots A à C, 09/12/2026

PR du pin 0.1.3 (#175) fusionnée. Second passage de T022 lancé par Lucas le
08/12 au soir, en `claude --permission-mode default`. Il mesure E40-10 :
chaque réponse coûtait une ou deux demandes d'autorisation. Le skill `start`
porte maintenant un hook `PreToolUse` qui n'autorise que l'appel `answers` et
l'écriture d'un fichier de réponse (étapes 50 et 51). Exception à T017
acceptée par Lucas. PR #176, plugin 0.1.4.

Trois lots demandés par Lucas le 09/12 (étapes 52 à 55, verdict [SECU] :
fusionnables) :

- A, #179 : la cible locale s'appelle « Local », jamais « PC » ni
  « on-premise », puisque l'on-prem serveurs reste hors MVP ;
- C, #180 : la page web propose des réponses aux questions libres, avec
  « Autre, je l'écris » ; `celian web --github-account` ;
- B : une question de charge attendue (`small`, `medium`, `large`) qui
  dimensionne la couche GCP (réplicas, PDB, Cloud SQL `REGIONAL` pour `large`).
  La description se pose après les choix d'architecture, et ses propositions
  les disent.

CI légère par PR, complète la nuit (étape 56, décision de Lucas du 09/12) : une
PR de code lance 24 jobs au lieu de 47, les tests sur kind, `offline-*`,
`gcp-on-kind`, `scan-images-arm64`, `matrix-boot`, `matrix-update` et
`matrix-trial` sautent sur PR et tournent à 02:41 UTC et à la demande, et
`pre-commit` laisse à `cli` le pytest des hooks. Une PR qui porte l'étiquette
`ci:full` joue toute la CI : la PR du pin, que le verdict de la matrice refuse
sur un run léger, et tout correctif de sécurité pris sans le délai de 7 jours
(principe VI), que Renovate étiquette lui-même. Le ruleset exige toujours
`e2e-lite`, `e2e-standard`, `gcp-on-kind` et `scan-images-arm64` : sautés sur
une PR légère, ils comptent comme réussis, et sur un run complet ils bloquent
(verdict [SECU] du 09/12, M1). Rien à appliquer pour Lucas. Au backlog : un
run léger peut remplacer un run complet sur le même commit (E56-18).

### Fusions et correctifs de sécurité, 09/12 au 11/12/2026

Les PR #179, #180, le lot B (#182) et la CI légère (#184) sont sur `main`. Le
premier passage complet de la nuit, le 11/12 à 02:41 UTC sur `3d432e8d`, est
vert.

Deux failles ont bloqué la construction de l'image de l'API :

- CVE-2026-136270, `libc6` de l'image `aspnet:10.0.16-noble-chiseled` (#183,
  étape 57) : aucune image corrigée chez Microsoft. Exception courte validée
  par Lucas, qui expirait le 16/12/2026, prolongée le 15/12 jusqu'au 22/12 sur
  décision de Lucas (étape 60), pour poser le pin 0.1.5 sans attendre
  Microsoft. Un projet généré avant le correctif retire l'entrée à la main à
  son expiration, parce que `copier update` ne la retire pas (E57-8).
  À lever dès qu'une image porte `libc6` 2.39-0ubuntu8.13.
- CVE-2026-128145, `Microsoft.Bcl.Cryptography` 10.0.2, transitif (#185,
  étape 58) : avis publié le 10/12, toute restauration échouait en NU1903.
  Référence directe à 10.0.16, prise sans le délai de 7 jours avec `ci:full`.

La PR #186 ferme S55-2 : S15 refuse une validation qui accepte un mot inconnu.

### Rapport de GATE 5, 13/12/2026

Critère du brief : « un projet généré de bout en bout via l'entretien ». Il est
tenu par le premier passage de T022, le 07/12 : plugin installé depuis la place
de marché, entretien, `generate`, ADR, `check` vert (26 contrôles sur 26),
`deliver` jusqu'au commit local, en 7 min 17 s. `matrix-trial` rejoue chaque
nuit ce parcours, de l'entretien à la livraison, sur cinq combinaisons : vert
les 11, 12 et 13/12, la plus longue en 12 minutes, sous la cible de 15
(E36-10, E38-2 : rien à arbitrer).

Ce qui reste ouvert, sans bloquer la gate :

- le second passage de T022 (08/12, plugin 0.1.3) s'est arrêté à la question
  4 : le parcours en cible Local et GCP, en mode `default`, avec `task up` sur
  le poste et un vrai dépôt GitHub, n'a pas été fait par une personne ;
- le plugin publié est 0.1.4 : la question de charge, les propositions de la
  page web et le libellé « Local » attendent le pin 0.1.5, lui-même bloqué par
  l'exception de l'étape 57 (CVE-2026-136270), qui expire le 16/12. Un pin posé
  avant enverrait dans chaque projet généré une exception qui fait échouer sa CI
  dès le 17/12, et que `copier update` ne retire pas (E57-8) ;
- le reliquat d'après la GATE 5 : S47-4, documenté dans `gcp/README.md` sans
  correction (le contournement par un plan ciblé n'a pas été joué, principe
  X), et E56-18. S41-1 à S41-3, S44-1 et S44-2 étaient fermés depuis le 08/12 ;
  S41-4, S47-8, S47-10, E43-6, E44-4 et S55-1 l'ont été le 14/12.

Décision demandée à Lucas : passer la GATE 5 sur ces faits.

## Phase 6, acceptation et démo : plan court

D'après le brief (section 5) : test du critère du MVP par une personne
extérieure, documentation utilisateur et README, vidéo de démo. GATE 6 : MVP
livré.

1. Documentation : `README.md` remis à jour et `docs/guide-utilisateur.md`,
   écrits le 13/12 par [DOC] dans le même lot que ce rapport.
2. Pin 0.1.5 avec `ci:full`. Le 15/12, aucune image `aspnet` chiseled ne
   portait `libc6` 2.39-0ubuntu8.13 : Lucas a choisi de prolonger l'exception
   de 7 jours, jusqu'au 22/12, et de poser le pin sans attendre (étape 60).
3. Test du critère par une personne extérieure, organisé par Lucas : elle lance
   la commande, répond à une dizaine de questions, et obtient en moins de 15
   minutes un dépôt qui démarre sur son PC et se déploie sur GCP, avec une CI
   qui passe. Feuille de mesure : [docs/acceptation-mvp.md](docs/acceptation-mvp.md).
   À trancher avant la session : le PRD (section 7) fait l'apply sur un projet
   GCP de Lucas, la consigne parle de celui de la personne. La partie GCP
   demande l'accord écrit de Lucas et un budget validé par [FINOPS]
   (principe X). Risque relevé par [QA] : la CI du premier envoi, e2e compris,
   peut à elle seule dépasser 15 minutes.
4. Vidéo de démo, par Lucas.
5. Figer ce que reçoit l'utilisateur. `marketplace.json` donne au plugin une
   source relative, et une place de marché ajoutée sans `ref` « defaults to
   the repository's default branch »
   (<https://code.claude.com/docs/en/plugins/marketplace-reference.md>, lu le
   14/12/2026) : les skills et les questions du plugin suivent `main`, alors
   que la CLI suit `celian.pin`. Un changement de skill fusionné sur `main`
   arrive donc chez l'utilisateur sans la PR du pin ni `ci:full`. La même page
   dit que `claude plugin marketplace add` accepte `owner/repo@ref` ou
   `owner/repo#ref`, un tag ou un SHA complet. Proposition du DSI : un tag
   `plugin-v<version>` sur le commit de chaque version du plugin, et
   l'installation documentée en `Endikk/CELIAN@plugin-v<version>`. Pousser
   un tag revient à Lucas.

Prochain : validation de la GATE 5 par Lucas, puis les points 2 à 4.

Renovate, 07/12/2026 : #155, #149, #145, #152 et #154 fusionnées, #148 fermée
par Renovate. #151 (`ubuntu-26.04-arm`) attend une version d'actionlint qui
connaisse ce runner, disponible chez GitHub depuis le 17/09/2026.

## Phase 4, terminée le 05/12/2026 (GATE 4)

GATE 3 passée le 03/12/2026 : Lucas a validé le rapport et les propositions
des seize questions (« je valide ! »). Le même jour, Lucas a lancé
`scripts/github/apply-settings.sh` : le ruleset en ligne exige désormais
`cli`, `e2e-standard` et `golden-render`, identique au fichier sur ses onze
contrôles (vérifié par le DSI).

### Plan de la phase 4, validé le 03/12/2026

Spécification : [specs/003-validation-pipeline/spec.md](specs/003-validation-pipeline/spec.md).

1. [QA] Tableau combinaison par contrôle, puis spec 003 par Spec Kit.
2. [OPS] Démarrage sur kind des rendus qui ne démarrent jamais dans la CI.
3. [OPS] Job de verdict qui regroupe la matrice (D22), puis entrée dans le
   ruleset ; Lucas relance `apply-settings.sh`.
4. [DEV] Dettes de la phase 3 : E14-11, `_src_path` (question 12), D6.
5. Renovate : Lucas installe l'app après la relecture [SECU] de ses droits.

Décisions de Lucas du 03/12/2026 :

- Démarrage court (commande unique de démarrage, pods prêts, route de santé
  de l'API) sur `local-lite`, `local-standard` et `both-lite`. Le bout en bout
  complet reste au golden repo ; `gcp-only` passe E16.
- Le catalogue (T033, T041, T042, T043 de la spec 002) avance en lot
  parallèle, confié à [ARCHI].

Ajout du DSI, signalé à Lucas le 03/12/2026 : la mise à jour d'un projet de
N à N+1 par la CLI (US3 de la spec 003). Le plan court ne la nommait pas, mais
le PRD (US-011), l'ADR-002 (conditions 4 et 9) et H12 de la spec 002 la
placent dans la matrice de la phase 4. Elle porte la question 12
(`_src_path`).

Décisions de Lucas du 03/12/2026, sur les recherches du plan :

- `gcp-only` : preuve d'identité de sa couche `gcp` avec celle du golden, au
  lieu d'E16 (D25). E16 n'est pas rendu sans `local` et Config Sync ne lit
  qu'un commit poussé.
- E5a-36 : les trois champs ouverts d'`identity` sur `gcp` passent
  `blocking: true`, sans effet sur aucun rendu.
- E5a-33 : [OPS] cherche en lecture seule un contournement au jeton du cache
  sur GKE ; la décision vient avant la GATE 6.
- E5a-13 : le chart `valkey` garde la gouvernance `foundation`.

Décisions du DSI du 03/12/2026, détaillées dans
[le plan de la spec 003](specs/003-validation-pipeline/plan.md) :

- D23 : un rendu `lite` démarre toujours en `lite`. Aujourd'hui, au-delà de
  3584 Mio, il choisit `standard` et appelle `flux.sh`, absent de son rendu.
- D24 : workflow `blueprint-matrix.yml` à parties explicites, verdict
  `blueprint-matrix`.
- D26 : `_src_path` vaut l'adresse publique de CELIAN, redirigée vers le clone
  de la CLI sans réseau ; `_commit` porte le SHA complet ; `celian update`
  rend 3 quand la mise à jour laisse des conflits, ce qui étend D9.
- D27 : tout lien relatif d'un rendu mène à un fichier du rendu (6 liens morts
  dans le golden au 03/12/2026).
- D28 : un test refuse dans les cinq rendus l'appel d'un fichier absent et la
  lecture d'une variable jamais affectée (E14-11).

### Lot 1 de la phase 4, 03/12/2026

Étapes 15 à 21 et 16b de la spec 003, intégrées et poussées en une PR :
profil `lite` réparé (D23), workflow `blueprint-matrix.yml` à parties
explicites et verdict exigé (D24), identité des couches `gcp` (D25),
`celian update` (D26), liens morts et appels absents (D27, D28), shellcheck
des projets rendus (E16-6). Le lot catalogue est fusionné par #132. Le
ruleset du fichier exige `blueprint-matrix` et `gcp-on-kind`, et chaque
contrôle requis porte `integration_id` 15368 (P2 de [SECU]) ; Lucas relance
`apply-settings.sh` après la fusion.

Reste pour la GATE 4 : les durées de trois runs (SC-007), l'essai de SC-003,
la comparaison du ruleset en ligne. Suites de [SECU] pour le lot 2 : un job de
scan d'images pour `gcp-only` avant toute livraison (E22-14), le refus des
liens symboliques par `celian update` avant la phase 5 (E22-12), la version
de uv figée (E22-17). Décision avant la GATE 6 : le jeton du cache sur GKE
(R5, E5a-33). À Lucas : révoquer l'ancien jeton `ghp_`, puis installer
Renovate selon `docs/securite/renovate-installation.md`.

Fait le 04/12/2026 : #133 fusionnée (`c92f65d`) ; ruleset en ligne identique
au fichier, treize contrôles exigés avec `integration_id` 15368 (T036) ;
jetons classiques révoqués, jeton à grain fin `celian-agents` en place, essai
du 403 réussi (ADR-016, condition 3) ; Renovate installé, premières PR #135
et #136 fusionnées (T028) ; SC-003 prouvé par la PR d'essai #138 (T033) ; durées
de la matrice relevées, 9 à 13 minutes par run (T034).

### Lot 2 de la phase 4, 04/12/2026

Décidé par le DSI, Lucas absent. Étapes 25 à 27 de la spec 003 et trace du
lot 1 : job `scan-images` pour les projets `gcp-only` (E22-14 levée),
`celian update` refuse un fichier qui n'est pas ordinaire et écrit son verrou
par `os.replace` (E22-12), uv figé en 0.13.10 et données de test des
politiques exclues de Renovate (E22-17). Relecture [SECU] favorable, réserve
de rédaction E28-10 corrigée. Suites pour le lot 3 : mise en commun des deux
scripts de scan, forme d'inventaire pour un fichier propre aux rendus
`gcp-only`, un vrai passage du scan `gcp-only` avant de livrer un tel projet,
la course `lstat` de `update` avant la phase 5, le faux fournisseur dans les
projets générés avec `gcp` (E28-3, E28-5, E28-8).

Lot 2 fusionné par #139 (`8dcec15`) ; CI de `main` verte sur ce commit
(`blueprint-matrix`, run 47249128358).

### GATE 4, passée le 05/12/2026

Rapport présenté le 04/12/2026 : les neuf critères de succès de la spec 003
sont atteints, chacun avec sa preuve. Réponses de Lucas du 05/12/2026 :

1. GATE 4 validée ; la phase 5 démarre sans présentation du plan court.
2. Cible de SC-007 : un run de `blueprint-matrix` en 15 minutes au plus.
3. T041 : la condition de révision de l'ADR-009 n'est pas déclenchée.
4. Permission Packages de Renovate : Lucas ne sait pas si son compte porte des
   paquets privés. Le jeton des agents ne lit pas l'API des paquets (403) :
   Lucas regarde la page des paquets de son compte.
5. Front npm du blueprint : le DSI évalue l'intérêt de le faire suivre par
   Renovate.
6. .NET : Lucas demande un benchmark Python contre .NET pour l'API du
   blueprint (BENCH-018), et décidera sur son résultat. La mise à jour vers
   .NET 11 reste non cochée d'ici là.

## Phase 3, terminée le 03/12/2026 (GATE 3)

GATE 2 passée le 01/12/2026. Lucas a joué la démo avec le fil rouge du DSI (D01,
mail de Keycloak reçu dans Mailpit), délégué au DSI les trois décisions
ouvertes (« je te le laisse choisir »), puis demandé la suite (« fais la suite,
perds pas de temps »). D05 manuel est abandonné (T156). Les décisions du DSI
listées plus bas sous « Confirmations demandées à la GATE 2 » sont tenues pour
confirmées.

### Plan de la phase 3

Le plan court du DSI, questions tranchées par délégation le 01/12/2026 :

1. Spec Kit : spec 002 (template, schéma de la spec v1, CLI `validate` et
   `generate`, schéma C4), plan et tâches.
2. Schéma de la spec v1 (JSON Schema 2020-12, ADR-001) et exemples ; `cli
   validate`.
3. Catalogue complété (base, cache, identité, mail de test, miroir) et
   résolution de la spec vers le catalogue.
4. Blueprint Copier tiré du golden : un seul modèle, `copier.yml` à la racine
   du dépôt avec `_subdirectory`, `local/` et `gcp/` en dossiers conditionnels.
5. `cli generate`, génération croisée (cibles et profils) et CI.
6. Schéma C4 de l'architecture du projet, en Mermaid, généré depuis la spec
   (ajout de Lucas du 01/12/2026).

Réponses aux questions du plan : le golden devient le rendu du blueprint,
régénéré et comparé par la CI, et ne s'édite plus à la main ; l'option
auto-hébergée sur `gcp` se décrit au catalogue en phase 3 et se teste en phase
4 ; le blueprint reste dans le dépôt de CELIAN (`_subdirectory`), un second
dépôt seulement si l'essai échoue ; « passe sa CI » veut dire les jobs sans
cloud du golden lancés sur le dépôt rendu, dans la CI de CELIAN.

### Les étapes de la phase 3

La spec 002 (`specs/002-blueprint-spec-cli/`, PR #125) découpe la phase en
quatorze étapes. Les agents les avancent par vagues, chacune sur ses fichiers :

| Vague | Étapes | Contenu |
| --- | --- | --- |
| 1 | 1 à 5b | socle de la CLI, essais de Copier et ADR-020, schéma de la spec v1, `celian validate`, catalogue complété, résolution de la spec |
| 2a | 6, 7, module C4 | inventaire du golden repo, `celian generate`, module de génération du C4 |
| 2b | 8, 9, 10, preuve C4 | couches commune, `local` et `gcp` du blueprint, diagrammes C4 dans le rendu |
| 2c | 12, 13 | golden repo égal au rendu du blueprint, génération croisée, ADR-023 |
| après | 14 | mesures, documentation, clôture, GATE 3 |

### Fait (phase 3), état au 03/12/2026

- Spec 002 : spécification, plan et tâches (PR #125).
- Connexion de l'application (PR #126, décision de Lucas du 01/12/2026) : le
  front se connecte par Keycloak (ADR-019 proposé, BENCH-017), l'API vérifie
  les jetons et chaque note appartient à son sujet, `task access` imprime les
  adresses et les identifiants locaux dans le terminal, visite guidée dans le
  README du golden repo. Le correctif de la fin de PR (profil complet de
  l'utilisateur de test, suppression du client de test par son propre
  identifiant) est noté E-LOGIN-19 et E-LOGIN-20.
- Vague 1 (PR #127) : CLI `celian validate`, schéma de la spec v1 (ADR-021),
  catalogue en version 2 (ADR-022), disposition du blueprint (ADR-020). Relue
  par [SECU] le 02/12/2026.
- Correctif de la chaîne d'images (PR #128) : busybox monté à 1.37.0-r32 dans
  l'image du front (CVE-2026-140044).
- Vague 2 (PR #130, fusionnée le 03/12/2026) : `celian generate`, blueprint
  Copier en couches commune, `local` et `gcp`, diagrammes C4 en Mermaid dans
  `docs/architecture.md` du rendu, inventaire du golden repo. Le golden repo
  est désormais le rendu du blueprint, et le job `golden-render` refuse tout
  écart. Génération croisée des cinq combinaisons de cibles et de profils
  (job `blueprint-matrix`), CI du projet généré (ADR-023 proposé). Correctifs
  de la relecture [SECU] de la CLI. La CI est verte sur les 31 jobs au HEAD
  `7f029fd`, les cinq combinaisons comprises.
- Trouvé en fin de vague et corrigé avant la fusion : trois motifs Renovate
  qui ne trouvaient aucun fichier (E14-10), S37 et D21 (E14-8, E14-9), S21
  et S23 en `gcp-only` (E13-25, E14-12), digests et texte neutre (E14-13).
- Durées (T104) : le rendu prend de 3 à 6 s dans la CI, de 10 à 13 s sur le
  poste ; SC-009 (moins de 60 s) tient.

### GATE 3, passée le 03/12/2026

Lucas a validé le rapport et les propositions des seize questions. Après la
validation, le DSI a repassé sur ce qu'il demandait, et corrige trois points :

- Question 8 (T088) : vérifiée par le DSI dans un navigateur le 03/12/2026.
  Les trois diagrammes de `golden/saas-b2b/docs/architecture.md` s'affichent
  sur `main` (contexte, cible `local`, cible `gcp`), sans erreur dans la
  console. Défaut cosmétique : des libellés se chevauchent dans la boîte
  Valkey du diagramme `local`, effet de la disposition automatique de Mermaid.
- Question 13 : la liste blanche compte neuf lignes, et non sept. Les deux de
  plus viennent de l'étape 11 (E11-16) : la couche vide de l'essai hors ligne,
  une constante du format OCI, et le faux identifiant d'image du faux miroir
  des tests de préparation. Aucune n'est une image que Renovate lit.
- Question 15 : les écarts de la fin de vague manquaient. Le DSI a lancé un
  `perl -pi` pour S21 (E13-25) et a réécrit un commit déjà poussé sur la
  branche de #129 (amend puis `--force-with-lease`, avant la fusion en
  squash). L'agent S23 a rendu `gcp-only` à la main avec awk pour prouver son
  rouge, sans Python ; l'agent S37 a supprimé puis recréé le fichier `.git` de
  son worktree (E14-8). Rien n'a touché au réseau ni à un secret.

Questions 3 et 10, ce qui reste à Lucas : le ruleset en ligne date d'avant la
PR #100. Il n'exige ni `e2e-standard`, ajouté au fichier par cette PR, ni
`golden-render`, ni `cli`, que la PR de clôture de la GATE 3 ajoute au
fichier. Lucas lance `scripts/github/apply-settings.sh` une fois cette
dernière fusionnée.

D22 (DSI, 03/12/2026) : `blueprint-matrix` n'entre pas dans le ruleset
combinaison par combinaison. Le dépôt n'exige jamais un job de matrice partie
par partie (`tests/ci/e2e-split-test.sh`). Un job qui regroupe les cinq
combinaisons vient en phase 4, puis entre dans le ruleset.

### Décisions du DSI du 2026-12-02

Prises avant l'étape 8 sur les questions de l'inventaire, de la relecture
[ARCHI] et des étapes 7 et 11. Texte complet dans
`specs/002-blueprint-spec-cli/golden-inventory.md`. Elles attendent la
confirmation de Lucas à la GATE 3.

- D1 : `project.repository` obligatoire sous la cible `gcp` ; `root-sync.yaml`
  revient au blueprint, rendu depuis la spec.
- D2 : `project.name` de 4 à 20 caractères sous `gcp`. Les noms dérivés tiennent
  dans 63 caractères (57 pour un nom de 40), mesure du 2026-12-02.
- D3 : `renovate.json`, `Taskfile.yml` et `.betterleaks.toml` restent au
  blueprint. L'effet d'une modification locale sous `copier update` n'est pas
  prouvé (E8-5, risque R-11).
- D4 : `security/scan-exceptions.yaml` au projet, premier rendu avec la liste
  vide.
- D5 : README scindé, `README.md` court au projet, `docs/blueprint.md` au
  blueprint.
- D6 : les renvois à CELIAN (ADR, specs, RS, écarts) restent tels quels en
  phase 3 ; une ligne de `docs/blueprint.md` renvoie au dépôt public. Dette
  pour la phase 4.
- D7 : `x01-standalone-copy.sh` (propriétaire `celian`) n'est pas porté dans les
  projets ; l'étape 12 le sort de `golden/saas-b2b/`.
- D8 : un fichier `only_profile` se rend seulement si `local` est visée et que le
  profil correspond ; un rendu `gcp` seul n'en contient aucun.
- D9 : codes de sortie de `generate` : 1 spec refusée, 2 tout le reste.
- D10 : plancher de Copier 9.19.1, comme le code (note datée dans l'ADR-002).
- D11 : les gardes sur `!include` et `_templates_suffix` sont gardées et testées.
- D12 : `gcp/tofu/terraform.tfvars.example` gabarit, `name` et `app_namespace`
  égaux au nom du projet ; l'étiquette `owner` reste saisie.
- D13 : « GitHub » et « Google Cloud » restent des constantes du module C4 ;
  titres des diagrammes en sections Markdown ; [ARCHI] complète la table du
  contrat C4.
- D14 : hôte public sur GCP (`localhost` gardé) et registre des images sur GCP,
  hors de l'étape 8 ; deux risques présentés à la GATE 3 (R-47).

Décision de l'ADR-022, du même jour : aucun champ `pending` du catalogue n'est
bloquant (36 champs, dont dix reclassés). `celian validate` avertit d'une ligne
par champ ouvert et le README généré les liste sous « À faire avant le premier
apply » (T109, test en rouge). Les trois champs de sécurité les plus lourds :
zot en root si l'essai non root échoue, racine de Keycloak inscriptible,
`auth-policy` du cache sur `gcp` (R-48).

Six autres décisions, prises le même jour pendant la vague 2, sur les blocages
de l'étape 9 (E9-10, E9-11) et la relecture [SECU] de la vague 2c. Texte
complet dans le même fichier, confirmation attendue à la GATE 3 :

- D15 : Renovate suit le blueprint (`blueprints/saas-b2b/`) et ignore
  `golden/**`. Le golden se régénère à la main dans la PR de Renovate, et
  `golden-render` reste rouge tant qu'il ne l'est pas.
- D16 : `local/vendor/envoy-gateway/gateway-helm.yaml` reste un fichier
  constant du blueprint, avec ses digests. Le nom du projet y devient un jeton
  neutre fixe, remplacé au moment de l'apply. Ni `NamespaceSelector` (ADR-005)
  ni inclusion de fichier.
- D17 : `image-inventory.sh`, `s02-vendor-sums.sh`, `s25-inventory.sh` et
  `s43-auth-mode.sh` deviennent des gabarits à blocs `gcp`. Un rendu `local`
  seul ne porte aucune trace de `gcp/`.
- D18 : le nommage `{% if 'local' in targets and profile == 'standard' %}` est
  accepté pour les fichiers `only_profile`.
- D19 : l'expéditeur SMTP de Keycloak devient `keycloak@idp.invalid`.
- D20 : un projet généré ne nomme ni Lucas, ni les rôles internes de CELIAN,
  ni « décision du DSI ». Un test le vérifie sur le blueprint.
- D21 (03/12/2026) : une exception de `.betterleaks.toml` peut nommer un
  dossier conditionnel de Copier par son chemin exact (`{`, `}`, `%`, `'`,
  `=`, espace), jamais par un joker. S37 l'accepte. Les deux données de test
  concernées sont déjà dans l'historique de la branche, que le scan lit en
  entier, et on ne réécrit pas l'historique.

### Questions pour la GATE 3

1. Champs non bloquants de l'ADR-022 : confirmer la lecture assouplie du
   principe IV (un champ ouvert avertit, le README le liste). Si Lucas refuse,
   tout champ ouvert bloque de nouveau et les cinq exemples de spec ne
   passent plus.
2. Build de setuptools sans empreinte (E1-3) : `--build-constraint` avec
   empreintes, ou limite acceptée jusqu'à la publication du paquet.
3. Job `cli` : le rendre obligatoire dans le ruleset.
4. Attribut `profiles` d'un compagnon (E5b-14) : valider cet ajout au schéma,
   que la décision du 2026-12-02 ne nommait pas.
5. `auth-policy` du cache sur `gcp` : champ ouvert, à fermer avant un `apply`
   réel (R-48).
6. D14 : hôte public et registre d'images sur GCP. Sans champ de domaine dans la
   spec, un projet GCP rendu n'est pas joignable de l'extérieur (R-47).
7. T041 : le temps de relecture d'une entrée de catalogue n'est pas mesuré.
   Quelqu'un chronomètre une relecture pour de bon avant de conclure sur la
   condition de révision de l'ADR-009.
8. T088 : Lucas ouvre `docs/architecture.md` du golden repo sur GitHub une fois
   la branche poussée et dit si les diagrammes C4 s'affichent (R-49).
9. ADR-023 : proposé à l'étape 12, à valider.
10. `golden-render` dans le ruleset : Lucas lance
    `scripts/github/apply-settings.sh` (droits admin) pour le rendre requis,
    seulement une fois le golden régénéré sur `main` (T094).
11. D15 : accepter un `golden-render` rouge dans chaque PR de Renovate jusqu'à
    la régénération manuelle, ou demander une régénération automatique.
12. `_src_path` : `.copier-answers.yml` d'un projet généré garde le chemin
    local du blueprint (ADR-020). À régler en phase 4, avec la source publiée.
13. Contrôle des digests (E7-24) : une liste blanche nominative de sept lignes
    (deux dans le rego, cinq `ImageID` des rapports de scan). À confirmer.
14. Garde sur `copier.yml` : une date en clair y est désormais refusée, parce
    que YAML la lit comme un horodatage hors de la liste fermée des tags.
15. Consigne Python des agents : quatre écarts pendant la vague 2 (deux
    `python3 -` lancés par erreur, à vide ; un appel direct à `read_config` par
    [QA] ; une configuration pre-commit improvisée hors du dépôt pour lire les
    rendus). Aucun n'a touché au dépôt ni au réseau.
16. D21 : confirmer qu'un chemin exact vers un dossier conditionnel de Copier
    suffit comme exception de scan, plutôt qu'une réécriture de l'historique.

## Phase 2, terminée le 01/12/2026

La phase 1 est terminée : la GATE 1 est passée le 20/11/2026. Lucas a validé
le même jour le plan court de la phase 2 : un golden repo SaaS B2B construit à
la main dans `golden/saas-b2b/`, spécifié par Spec Kit
(`specs/001-golden-repo-saas-b2b`).

### Plan de la phase 2

1. Spec Kit : spec 001 (PR #29, amendée par #39), plan (#37) et tâches (#40)
   fusionnés. Reste `/speckit-implement`, étape par étape.
2. Prérequis : BENCH-010 à BENCH-013 rendus, ADR-011 à ADR-014 acceptés.
   BENCH-014 (cache) rendu (#66), ADR-015 écrit (#67).
3. Squelette : couches commune, `local` et `gcp`, Taskfile, kind, conventions
   Git.
4. Application d'exemple : API .NET et front React.
5. Cible PC : Envoy Gateway, miroir zot, Secrets créés par `task up`,
   Postgres, cache, profils lite et standard.
6. Cible GCP : OpenTofu écrit à la main, `tofu validate`, conftest et Trivy,
   sans `plan` ni `apply`.
7. Tests et CI, dont le SBOM et le scan des images.

Gate de la phase : une démo de `task up` sur un poste propre, en profil
standard, avec le temps et le volume mesurés (R-04).

### Fait

- Phase 0 terminée le 15/11/2026 : dépôt, conventions Git et CI, release-please
  et Renovate, sous-agents et plugins, Spec Kit et constitution 1.0.0, vision,
  PRD, registre des risques, garde-fous contre la fuite d'identifiants, ruleset
  de `main` actif (PR #1 à #8).
- Étape 1 : gabarits de benchmark et d'ADR (PR #9).
- Étape 2 : analyse de douze outils existants (Q12). Aucun ne couvre entièrement
  plus de deux piliers ; Copier couvre la génération et le jour 2 (PR #10).
- Étape 3 : BENCH-006, BENCH-001 et BENCH-002, relus par [SECU] et [FINOPS],
  puis ADR-001 (spec en YAML et JSON Schema), ADR-002 (Copier, sous
  conditions) et ADR-003 (CLI en Python), au statut proposé. Risques R-23 et
  R-24 ouverts.
- Étape 4 : BENCH-003 mesuré sur le poste (k3d, kind, minikube), relu par
  [SECU] et [FINOPS], puis ADR-004 (kind, sous conditions), au statut proposé.
  Règle d'empreinte à seuils absolus entrée dans le gabarit de benchmark.
  R-04 et R-20 complétés par les mesures, R-25 et R-26 ouverts. Amendement de
  la constitution en 1.1.0 dans une PR dédiée (#13).
- Étape 5 : cinq benchmarks mesurés sur kind ou lus sans action cloud, chacun
  relu par [SECU] et [FINOPS], chacun suivi d'un ADR au statut proposé :
  - BENCH-008 et ADR-008 : code OpenTofu écrit à la main sur le provider
    `google`, GKE Autopilot, dix conditions (PR #16) ;
  - BENCH-004 et ADR-005 : Envoy Gateway sur le PC, contrôleur Gateway de GKE
    sur GCP, 86 contre 81 et 78 (PR #17) ;
  - BENCH-007 et ADR-007 : Secrets Kubernetes créés par `task up` sur le PC,
    synchronisés depuis Secret Manager par GKE sur GCP, à égalité avec ESO
    (82) et retenus par arbitrage du DSI (PR #18) ;
  - BENCH-005 et ADR-006 : aucun outil de boucle derrière `task up`
    (`docker build`, `kind load`, `kubectl apply`), 88 contre Tilt 74 et
    Aspire 63 (PR #19) ;
  - BENCH-009, ouvert par le DSI, et ADR-010 : Flux sur le PC, Config Sync
    sur GKE, 88 contre Argo CD 86 (PR #20).
- Étape 6 : catalogue des services, un fichier YAML par brique validé par
  JSON Schema, contrôle en CI avec règle de fraîcheur à 6 mois, et ADR-009 sur
  le format du catalogue et la lecture des principes III et V (PR #15).
- Risques : R-27 à R-33 ouverts ; R-04 et R-25 passés en probabilité forte ;
  R-15, R-17, R-19, R-20 et R-25 complétés par les mesures.
- GATE 1 passée le 20/11/2026, PR #23 à #28 fusionnées : release-please
  démarré à 0.1.0, principe VI amendé (constitution 1.2.0), règles de notation
  dans le gabarit de benchmark, PRD aligné, ADR-001 à ADR-010 acceptés,
  entrées `gateway`, `secrets` et `gitops` du catalogue.
- Phase 2, sessions 3 et 4 (20 au 23/11/2026), PR #29 à #40 :
  - spec 001 (#29), décisions de phase 2 dans le PRD et la feuille de route
    (#30), exception de sécurité de Renovate au délai de 7 jours (#31) ;
  - BENCH-010 (#32) et ADR-011 (#34) : miroir local zot 2.1.23 lancé par
    `task up`, seul mécanisme qui recrée le cluster hors réseau ; R-34 ouvert ;
  - BENCH-011 (#35) et ADR-012 (#36) : Postgres sans opérateur sur `local`
    (87 contre CloudNativePG 83), dérogation datée à ENF-03 pour les images
    officielles Docker ; R-35 ouvert ;
  - ADR-011 et ADR-012 acceptés (#38) ;
  - moins de demandes de confirmation dans les réglages du projet (#33) ;
  - spec 001 alignée sur les ADR-011 et 012, SBOM et scan des images ajoutés
    (#39) ; plan (#37) et 160 tâches (#40).
- Phase 2, fin de la session 4 (23 et 24/11/2026), PR #41 à #52 :
  - feuille de route (#41) ;
  - golden repo, étape 1 : squelette, CI `static` et `export` (#42) ; étape 2 :
    conventions Git du projet généré (#46) ;
  - BENCH-012 (#43) et ADR-013 (#44), accepté (#45) : Keycloak sur le PC,
    Identity Platform sur GCP ; R-36 et R-37 ouverts ;
  - BENCH-013 (#47) et ADR-014 (#49), accepté (#50) : Mailpit v1.34.0 sur le
    PC, rien sur GCP ;
  - redémarrage du nœud de BENCH-011 mesuré (#48), puis reporté dans
    l'ADR-012 (#51) ;
  - réglages du projet sans aucune règle `ask` (#52).
- Pause du 24/11/2026 au soir, le temps de supprimer les dernières demandes
  d'autorisation (#52). Reprise le même soir.
- Phase 2, session 5 (24/11/2026), PR #51, #53 et #55 :
  - ADR-016 et sa règle (#53) : les images de ghcr.io, quay.io et
    mcr.microsoft.com, que Renovate ne sait pas dater, attendent l'approbation
    de Lucas sur le tableau de bord ; dérogation datée au principe VI ;
    `renovate.json` de CELIAN contrôlé en CI ; règles `deny` contre l'écriture
    des agents dans le ticket du tableau de bord ; R-38 ouvert ;
  - règles du golden repo appliquées par le Renovate de CELIAN, Task et
    conftest suivis par Renovate, S23 durci après la relecture [SECU] (#55) ;
  - étape 3 du golden repo, API .NET, ouverte en PR (#54) ; R-39 ouvert.
- Phase 2, fin de la session 5 (25/11/2026), PR #54 à #70, fusionnées dans
  l'ordre :
  - golden repo, étape 5 (#57) : contrôles préalables de `task up`, soit le
    moteur local joint par socket unix seulement, les versions, la mémoire et
    le profil, les ports, et un kubeconfig ignoré ;
  - écarts relevés par les tâches reportés dans le plan, Trivy seul dans le
    PRD (US-009) (#58) ;
  - gitleaks daté par Renovate sur Docker Hub mais tiré de ghcr.io par le même
    condensat (#59) ; R-40 ouvert, gitleaks étant en maintenance ;
  - `CDPATH` ignoré dans tous les scripts, avec une garde (#60) ;
  - S23 refuse les entrées Renovate qui coupent, séparent ou détournent une
    mise à jour surveillée, et les gestionnaires maison hors des deux connus
    (#61) ;
  - étape 6 (#65) : cluster kind et miroir zot, job `e2e-lite` en CI ;
  - BENCH-014 (#66) : Valkey 9.1.4 à 86 contre Redis 7.2.17 à 69 ;
  - ADR-015 (#67), accepté par le DSI sur délégation de Lucas : Valkey sur `local`, Memorystore for Valkey sur `gcp`, avec
    un jeton pour le MVP ; dérogation datée à ENF-03 pour `valkey/valkey` ;
    R-41 ouvert ;
  - étape 3, API .NET (#54), fusionnée à 18 h 46 à Paris (17:46 UTC), quand les condensats .NET
    ont atteint 7 jours ; R-39 ouvert sur `cloudsqlsuperuser` ;
  - étape 13 (#64) : couche GCP écrite en OpenTofu, validée sans aucune action
    cloud ;
  - bits d'exécution de cinq scripts rétablis (#69) ;
  - cinq points `pending` du catalogue fermés (#70).
- Fin de session 5, nuit du 25 au 26/11/2026 : étape 7, première PR (#68),
  Gateway API et Envoy Gateway ; trois trous de la chaîne d'approvisionnement
  fermés en CI (#72), dont le job `envoy-render` ; ROADMAP (#71).
- Phase 2, session 6 (26/11/2026), PR #62, #63, #73, #74, #76, #79, #80 et
  #81, toutes relues par [SECU] et, pour `gcp`, par [FINOPS] :
  - étape 4, front React (#62), puis S20 durci côté front (#63) ;
  - S02 ferme la liste des clés d'une Kustomization : neuf clés admises,
    `helmCharts`, `generators` et `secretGenerator` refusés (#73) ;
  - étape 18, première PR (#74) : scan des images tirées, job `scan-images`
    requis ; images construites et images de `gcp` bloquantes, images tierces
    locales signalées dans le résumé du job ;
  - T110 (#76) : alerte budget dans la racine `gcp/budget/`, seuils 50, 90 et
    100 % du réel et 100 % du prévu, coût brut, aucun montant écrit ; R-42
    ouvert ; l'étape 13 est complète ;
  - T071 (#79) : `gateway-tls` fabriqué par un seul `openssl req -x509` sur la
    sortie standard, passé par un tube à `kubectl create -f -`, sans fichier ni
    argument ; T072 à T074 débloquées ;
  - registre `registry.opentofu.org` écrit dans les `source` des deux racines,
    S15 et S14 refusent un autre hôte (#80) ; Renovate lisait déjà l'hôte du
    verrou, aucune règle `registryUrls` n'est nécessaire ;
  - étape 20, première PR (#81) : Memorystore for Valkey dans la couche
    OpenTofu, CA par instance, politique de connexion limitée au sous-réseau de
    GKE ; le jeton attend une version du provider qui l'apporte.
- Phase 2, fin de la session 6 et session 7 (26/11 au 01/12/2026), PR #75 à
  #106 fusionnées, hors #77 (remplacée par #88) :
  - étape 8 (#75) : Secrets locaux créés par `task up` et Postgres ; miroir zot
    en lecture seule et image du proxy figée (#88, qui remplace #77) ; étape
    19 (#78), cache local Valkey ;
  - étape 7, seconde PR (#83), écouteur HTTPS ; étape 9 (#84), profil lite de
    bout en bout ; étape 11 (#92), README du golden repo ;
  - étape 14 (#87) : manifests de la couche GCP, vérifiés par le job
    `gcp-on-kind` ; étape 20, seconde PR (#96) : cache de GCP donné aux pods,
    sans le jeton, dont la ressource manque encore dans `google` 8.12.0 ;
  - étape 18, première PR (#90) : SBOM et scan des images construites ;
  - étape 10 (#91) : redémarrage du profil lite hors réseau ;
  - étape 12 (#100) : Flux dans le profil standard ; étape 15 (#101) :
    Keycloak ; étape 16 (#103) : Mailpit. Le profil standard est donc complet
    en code ;
  - CI du golden repo : tests de bout en bout dans le projet généré (#93),
    découpés en quatre parties avec cache (#98) ; correctifs #94 et #95 ;
  - BENCH-015 (#102) et BENCH-016 (#104), puis ADR-017 et ADR-018 (#105) ;
    l'API tourne sur l'image `aspnet` chiseled (#106, ADR-018) ;
  - catalogue et entretien : une cible cloud liste des options managées et
    auto-hébergées (#85, #86, constitution 2.0.0) ;
  - réglages : approbation des workflows de tout contributeur externe (#89),
    rythme de livraison dans le `CLAUDE.md` (#97).
- Phase 2, session 7, suite (01/12/2026), PR #107 à #120 fusionnées :
  - Betterleaks remplace gitleaks (#107, ADR-017) ;
  - étape 17 : mesures du profil standard (#108), démarrage à froid sur une
    connexion lente en un seul `task up`, miroir gardé d'un lancement à
    l'autre (#117) ;
  - main réparée trois fois : faille OpenSSL de l'image du front (#109), puis
    plancher `>=3.5.9-r2` au lieu d'une révision exacte qu'Alpine avait
    retirée (#119) ; téléchargements d'outils rejoués sur toute erreur
    (#110) ; `task up` relancé une fois quand le moteur répond en retard
    (#111) ;
  - E10 et le job `offline-standard` en profil standard (#114) ; images en
    marche scannées, SBOM gardés en artefacts, `task test:images` (#118) ;
  - S24, signature cosign du contrôleur d'Envoy Gateway vérifiée (#115) ;
  - quota régional de vCPU abaissé sur GCP (#116, valeur à confirmer) ;
  - couche GCP prête à lancer (#120) : racine d'amorçage (bucket de l'état,
    KMS, Workload Identity), plan sur PR par un compte en lecture seule
    derrière un environnement à relecteurs, aucun apply en CI, `tofu test`
    avec providers simulés, parcours « projet existant » (réutilisation et
    blocs `import`), liste blanche des providers, des sources de données et
    des arguments du provider ;
  - T159 cochée (#113), déjà faite par #58.
- Démo de la GATE 2 mesurée (#121) : T155 et T160 cochées. Reste ouverte :
  #22 (release-please).

### Décisions de Lucas

- 15/11/2026 : GATE 0 validée, Q1 à Q12 tranchées, ECC désactivé, dépôt public
  voulu, plan de la phase 1 validé.
- 19/11/2026 : Score entre dans les options de BENCH-001. BENCH-008 est créé
  pour les modules OpenTofu de GCP. Deux risques sont ajoutés (R-21, R-22). La
  section « Ce qui le distingue » de la vision parle désormais d'assemblage.
  Copier est accepté comme seule option de BENCH-002, avec le prérequis du jour
  2 (US-011). La mise à jour d'un projet généré passe par la CLI de CELIAN ; les
  montées de version de sécurité de Copier échappent au délai de 7 jours ; les
  seuils de bascule vers le repli de R-22 sont validés (ADR-002). Pour BENCH-003,
  la règle d'empreinte de [FINOPS] est validée et kind est retenu pour la cible
  PC ; la clé en 0777 relevée chez minikube n'est pas signalée. Lucas autorise
  le DSI à avancer seul pendant son absence, sans poser de question, les points
  à trancher étant gardés pour son retour.
- 20/11/2026 : Lucas fusionne les PR #13 à #21. Puis GATE 1 : Lucas retient la
  lecture des principes III et V de l'ADR-009 (III fixe les candidats d'une
  cible, V départage) ; un débit visé entre dans le critère d'acceptation,
  valeur proposée par [FINOPS] après le golden repo, et le profil lite
  n'embarque pas GitOps ; les trois règles de notation provisoires entrent
  dans le gabarit de benchmark ; le principe VI est amendé pour laisser passer
  les correctifs de sécurité qui passent la matrice ; aucun contexte GKE sur
  le poste avant la GATE 2 ; Lucas lit lui-même les grilles tarifaires de GCP
  avant la GATE 2. Il confirme les quatre décisions du DSI ci-dessous, et
  délègue au DSI l'acceptation des ADR : les ADR-001 à ADR-010 passent au
  statut accepté.
- 20/11/2026, lancement de la phase 2 : Lucas valide le plan court du golden
  repo. Postgres local passe d'abord par un benchmark (BENCH-011), avant
  l'écriture de la couche locale. Aucun déploiement réel sur GCP pendant la
  phase 2. Le critère des 15 minutes se mesure en profil standard, et non en
  profil lite. Le profil standard est le profil lite plus Flux, Keycloak et
  Mailpit ; Keycloak et Mailpit passent chacun par un benchmark avant d'entrer
  dans le golden repo (BENCH-012, BENCH-013). Ces décisions sont reportées dans
  le PRD (US-005, ENF-01, ENF-05, section 7).
- 20/11/2026, session 4 : `docker run` autorisé pour le seul registre miroir
  de BENCH-010.
- 21/11/2026 : réglages du projet sans les 8 règles `ask` fréquentes ni le
  blocage des lectures (#33) ; Postgres sans opérateur sur `local` ;
  dérogation datée à ENF-03 pour les images officielles Docker ; mesure du
  redémarrage du nœud de BENCH-011 autorisée ; ADR-011 et ADR-012 acceptés
  avec les réponses proposées ; moteur du cache par un benchmark court
  (BENCH-014) ; Flux livré avec sa liaison suspendue dans le profil standard ;
  SBOM et scan des images dans la spec 001.
- 23/11/2026 : Trivy seul pour le SBOM et le scan (écart avec Syft, nommé par
  le PRD, à reporter dans le PRD) ; aucune image de cache provisoire, le
  profil lite attend l'ADR-015.
- 24/11/2026 : Identity Platform sur `gcp`, élimination d'Authentik
  maintenue, dérogation datée à ENF-03 pour Keycloak ; rien sur `gcp` pour le
  mail de test, dérogation datée pour Mailpit ; ADR-013 et ADR-014 acceptés ;
  plus aucune règle `ask` dans les réglages du projet (#52). Pour les images
  sans date, approbation manuelle sur le tableau de bord de Renovate, cochée
  par Lucas seul. Réponses aux questions de l'ADR-016 : dans le projet généré,
  une personne qui maintient le projet coche, jamais un agent ; dérogation
  relue au plus tard le 2027-02-24 ; tableau de bord lu chaque semaine et sur
  alerte de [SECU] ; gitleaks tiré de Docker Hub, à essayer dans une PR à
  part.
- 25/11/2026 : BENCH-014 lancé quand le Mac était sur secteur ; benchmark des
  scanners de secrets (gitleaks, Betterleaks, TruffleHog, Kingfisher au
  moins) après le golden repo, avant la mise en template, et au plus tard le
  2027-03-21 ; gitleaks daté sur Docker Hub, tiré de ghcr.io ; feu vert aux
  étapes 6 et 13, puis délégation complète au DSI pendant son absence,
  fusions comprises, avec le choix du modèle des agents selon la tâche.
- 26/11/2026 : tous les sous-agents tournent sur Sonnet, Opus reste à la
  session principale.
- 26/11/2026 : « Cloud SQL peut être une solution ! Cela doit faire partie de
  l'analyse à faire quand l'utilisateur passe un entretien. Si il faut utiliser
  des solutions full cloud tu peux, mais il faut la bonne raison ! Hybride,
  etc. » Le principe III passe en 2.0.0 : sur un cloud, le service managé est
  une option, et l'entretien choisit brique par brique avec une raison écrite
  (PRD US-013 et US-014, complément de l'ADR-009, R-43). Effet sur le MVP : le
  golden repo construit et teste sur `gcp` la variante managée (Cloud SQL,
  Memorystore). La variante auto-hébergée sur GKE, qui peut reprendre la couche
  de données `local` (Postgres et Valkey dans le cluster), entre comme option de
  blueprint en phase 3 ou 4 si la matrice de tests le permet. Deux options au
  plus par brique dans le MVP, et une option non testée n'est jamais proposée.

- 26/11/2026 : plus aucune attente d'une date ou d'une heure : un agent
  fusionne dès que la CI est verte.
- 30/11/2026 : les agents codent en lot, en local et en parallèle, et la CI
  joue les tests sur kind à la fin.
- 01/12/2026 : rythme de livraison écrit dans le `CLAUDE.md` (#97) : l'agent
  fusionne sa PR en squash quand la CI est verte et le verdict [SECU] rendu,
  le rouge se prouve en local avec le test et le code en commits séparés, les
  écarts vont dans la section de leur étape sous `E<étape>-<n>` (la liste
  unique s'arrête à 234), [SECU] relit une fois par lot. Le ruleset n'exige
  plus une branche à jour. Aucune machine payante. ADR-017 (Betterleaks) et
  ADR-018 (image `aspnet` chiseled) acceptés.
- 01/12/2026, soir : plus de PR au fil de l'eau, les agents travaillent en
  local et le DSI pousse en fin de lot ; les recherches sur Internet vont à de
  nombreux agents Haiku en parallèle, chaque fait sourcé et daté. Sur GCP,
  CELIAN ne déploie pas lui-même : le projet livré doit marcher quand
  l'utilisateur le lance sur son propre GCP (amorçage, secrets, CI, guide), et
  aider l'utilisateur qui a déjà un projet ou des ressources (#120).
- Constitution 2.0.0 (26/11/2026, déjà notée ci-dessus) : l'entretien choisit
  le mode d'hébergement brique par brique. Le résumé du principe III dans le
  `CLAUDE.md` dit encore « services managés du fournisseur » : à aligner dans
  une PR à part, la constitution l'emportant.

### Décisions du DSI pendant l'absence de Lucas, confirmées à la GATE 1

- Règles de notation provisoires, appliquées à tous les benchmarks de
  l'étape 5 : volume noté sur linux_amd64, pire cas des systèmes de Q5 ;
  plate-forme de base (cluster kind, CRD Gateway API, gateway) comptée contre
  500 Mo, chaque couche suivante contre ses propres seuils, le cumul en
  sensibilité ; mémoire d'une couche lue au nœud, moins le nœud kind seul.
- BENCH-005 : US-005 (« démarrent dans le cluster local ») sert de critère
  éliminatoire, ce qui écarte Docker Compose et la boucle locale d'Aspire ;
  une option sans outil de boucle est ajoutée après la première série.
- BENCH-007 : à égalité, les Secrets natifs sont retenus par le principe III,
  dans la lecture de l'ADR-009.
- BENCH-009 : une règle d'égalité, posée avant la série de référence, qui
  aurait gardé Argo CD ; elle n'a pas joué.
- R-04 et R-25 passés en probabilité forte.

### Décisions du DSI, session 4

- Arbitrages de BENCH-010 (zot dans tous les profils, garder le cluster en
  commande explicite seulement) et de BENCH-011 (grille réconciliée des deux
  relectures).
- BENCH-012 : Authentik éliminé sur le critère de licence, à titre provisoire
  (code sous licence non OSI chargé au démarrage de l'image officielle) ;
  Keycloak mesuré en mode `start` ; le fournisseur d'identité partage le
  Postgres de la stack, avec sa propre base et son propre rôle.
- BENCH-013 : l'interface web est requise ; Mailpit mesuré en v1.34.0 sous
  l'exception de sécurité du principe VI.
- BENCH-014 : la version locale du cache suit la ligne que Memorystore sert
  par défaut.
- Golden repo : aucune authentification de l'exemple en local, elle arrive
  avec l'ADR-013, et aucun déploiement réel sur GCP sans elle ; CI du golden
  repo dans CELIAN seulement ; tests unitaires dans l'image de construction.
- Pas de deuxième palier de volume pour BENCH-012 et BENCH-013, dont les
  seuils étaient déjà hachés ; il ira dans le gabarit pour les suivants.

### Décisions du DSI, session 5

- ADR-016 accepté dans sa propre PR, Lucas ayant tranché toutes ses
  questions. S23 va plus loin que la proposition de [SECU] : l'entrée de
  l'ADR est exigée, et l'approbation refusée hors de `packageRules`. Le
  contrôle de CELIAN tourne dans le job `pre-commit`, déjà requis. Le job
  `export` reste non requis jusqu'à l'étape 18.
- RS-17, point 2 : les Dockerfile du golden repo restent suivis par le
  Renovate de CELIAN.
- Étape 3 : l'historique de `dotnet/versions` date un condensat passé de
  mcr.microsoft.com ; codes 413 et 415 ajoutés au contrat de l'API ;
  condensats .NET du 2026-11-18 gardés après la relecture [SECU]. NU1900
  (données d'audit NuGet injoignables) reste un avertissement.
- Étape 4 lancée sur la branche de l'étape 3 ; sa PR s'ouvre après la fusion
  de #54.
- 25/11/2026 :
  - les étapes fusionnent dans l'ordre des dates où leurs images atteignent
    7 jours ; les écarts des tâches sont renumérotés à chaque rebase ;
  - S23 reste strict pour le projet généré aussi : un groupe ou un registre de
    plus passe par une PR relue ;
  - S29 : un `.npmrc` ou un `nuget.config` ne nomme que le registre
    officiel ;
  - `KIND_EXPERIMENTAL_PROVIDER` et `KIND_EXPERIMENTAL_DOCKER_NETWORK` sont
    refusés ;
  - les leurres de E22 se créent par `docker container create` ;
  - T110 vit dans une racine séparée, `gcp/budget/`, pour qu'aucun rôle Owner
    ni Editor n'aille à l'identité de la racine principale ;
  - Cloud SQL plafonné à 2 vCPU, journaux de flux à 15 minutes et 10 %, Trivy
    sans requête sortante et avec ses règles embarquées ;
  - arbitrage de BENCH-014 : un jeton pour Memorystore, pas de deuxième palier
    de volume, le majorant pour la note et le pod pour le dimensionnement ;
  - le ticket chez `valkey-container` est laissé à Lucas ;
  - `local/vendor/` sort des hooks `no-em-dash` et de taille : ce sont des
    octets de tiers, vérifiés par `SHA256SUMS` ;
  - étape 7 lancée par délégation.

### Décisions du DSI, session 6

À confirmer par Lucas à la GATE 2, marquées comme telles dans les écarts :

- périmètre bloquant du scan des images (étape 18) : images construites et
  tout ce qui part sur `gcp`, une image non classée bloque ; images tierces
  locales signalées sans bloquer ;
- StackExchange.Redis 3.4.35 pour le client .NET du cache, par dérogation
  écrite au principe V (trois mainteneurs, aucune fondation), contre
  Valkey.Glide, dont les binaires Rust échappent à Trivy ; conditions de
  réouverture écrites (écart 93 de #78) ;
- même clé KMS pour les deux racines OpenTofu ; une clé propre à la racine du
  budget reste une option.

Autres arbitrages du 26/11/2026 :

- le condensat Postgres de l'ADR-012 est gardé ; #75 fusionne quand il atteint
  7 jours ;
- le miroir zot passe en lecture seule pour les anonymes avant l'étape 9 :
  l'essai sur kind a montré qu'un pod écrivait un manifeste (201) ;
- `envoy-render` compare l'image du proxy au défaut compilé du contrôleur et
  entre dans les contrôles requis ;
- l'étape 20 se fait en deux PR, la seconde après l'étape 14 ; le jeton
  Memorystore attend la version du provider qui l'apporte, puis 7 jours, puis
  [SECU] ; `nopass` refusé dans les ACL ;
- `openssl` et `awk` vérifiés par le contrôle préalable de `task up` ; E03
  compare l'empreinte du certificat servi à celle du Secret ;
- `Require` refusé pour la base sur `gcp`, seuls `VerifyCA` et `VerifyFull`
  passent ;
- l'étape 18 : arm64 scanné dans la seconde PR, aucune seconde source de
  failles avant la fin du golden repo, aucun identifiant Docker Hub en CI ;
- les quotas abaissés de R-05 sont portés par [FINOPS] et [OPS] à l'étape 14.

### Où en est le golden repo

Sur `main` au soir du 01/12/2026 : 162 tâches sur 166 de la spec 001, toutes
les étapes du golden repo fusionnées, démo comprise (#121). Restent :

- T154, D01 : la démo jouée par une personne qui découvre le projet ;
- T156, D05 : le redémarrage sur un poste réellement coupé du réseau, lancé
  par Lucas (`tests/bench/demo-offline.sh`, session d'agent fermée) ;
- T157 : le rapport final, avec D01, D05 et le débit visé de [FINOPS] ;
- T138 : le jeton de Memorystore, tant qu'aucune release de `google` après
  8.12.0 n'apporte la ressource (relu le 01/12/2026, R-41).

Mesures de la démo (#121, poste arm64 en Wi-Fi, caches du moteur présents,
donc des planchers) : lite à froid 225 et 262 s, à chaud 54 et 63 s ; standard
à froid 813 et 940 s, à chaud 88 s ; pic du nœud 1 234 Mio en lite et
2 151 Mio en standard. Débit nécessaire, calculé et non mesuré : 8,1 Mbit/s en
standard, 2,8 Mbit/s en lite. Relevés bruts hors dépôt, dans
`CELIAN-recherche/2026-12-01/gate2-releves-bruts/`.

### Avant la GATE 2

1. D05 par Lucas, réseau coupé et agents arrêtés : `prepare` en ligne (13 à
   16 minutes), `check` (les neuf hôtes en « cut »), puis `run`. Un
   `docker builder prune` avant l'essai casse la construction hors ligne
   (E18-19). Puis D01, Lucas jouant la personne qui découvre le projet.
2. [FINOPS] fixe le débit visé à partir de D02. E17-13 : le miroir tire entre
   4,6 et 9,7 Mbit/s, quelle que soit la ligne. E17-14 : en lite, le miroir
   peut être incomplet juste après `Ready:`.
3. E15-1 : connexion à la console Keycloak dans un navigateur, jamais
   essayée. E15-10 : Keycloak servi par le miroir hors réseau en standard.
4. E16-17 : R-36 dans les avis de Mailpit (`docs/risques.md`) ; Mailpit
   v1.34.1, que Renovate propose après ses 7 jours.
5. E12-23, décision du DSI : limiter la synchronisation de ghcr.io aux dépôts
   utilisés (`fluxcd/...`), au prochain lot.
6. R-44, condition d'entrée de la GATE 2 ; montant du budget en coût brut.
7. EG-29 : `task` tué par macOS (« Killed: 9 ») chez un agent, non reproduit
   ensuite ; le principe VII sur Mac reste à confirmer.
8. Couche GCP prête à lancer (#120) : EG-11 à EG-14 (rôle
   `container.clusterViewer` à essayer au premier plan réel, règle S15 sur
   `enforced = true`). Tant que ces suites ne sont pas faites, ne pas activer
   `gcp-plan.yml` sur un dépôt qui a des collaborateurs en écriture non sûrs.
9. Retirer à la main les worktrees et branches locales des étapes fusionnées
   (liste dans `CELIAN-a-nettoyer.md`).
10. Suite de Renovate : la règle des presets qui lisent `registryUrl` dans les
    commentaires. Le registre d'OpenTofu est réglé (#80).

La PR release-please « release 0.1.0 » (#22) reste ouverte : pas de release
tant qu'il n'y a rien à publier.

Points restés ouverts : ce que lit Flux sur le PC (ADR-010, question 1) ; la
gouvernance de Task ; les identifiants de services tiers sur le PC ; la
portée de la règle de fraîcheur du catalogue ; le propriétaire de la base
`app` sur Cloud SQL et les privilèges de l'API (R-39, T107) ; l'arrivée de
l'hôte et de la CA de Memorystore dans Config Sync (écarts 225 à 234)
; le montant du budget avant la GATE 2.

### Actions de Lucas, hors GATE

- lancer `scripts/github/apply-settings.sh`, qui applique le ruleset sans la
  branche à jour exigée et rend requis sur `main` les jobs de
  `.github/rulesets/main.json` (dont `unit`, `e2e-lite`, `e2e-standard`, `scan-images`,
  `scan-images-arm64` et `envoy-render`) ; il demande les droits admin ;
- révoquer l'ancien jeton classique `ghp_` et terminer le passage au jeton fin
  (R-07), point de sécurité le plus urgent ; puis essayer le jeton des agents
  sur un ticket de test, qui doit recevoir un 403 en REST et en GraphQL
  (ADR-016, condition 3) ;
- lire les grilles tarifaires de GKE, Cloud SQL, Memorystore for Valkey
  (`SHARED_CORE_NANO`), Config Sync, du réseau (dont Private Service Connect,
  dont l'outil des agents ne voit que le titre) et de Cloud Monitoring pour la
  région choisie, avant la GATE 2 (R-05) ;
- lancer un benchmark d'un moteur de conteneurs libre sous macOS, en
  remplacement possible d'OrbStack (le rapport de démo de #108 nomme OrbStack
  sans version relevée) ;
- décider du ticket chez `valkey-container` (ADR-015) ;
- installer l'app GitHub Renovate, seulement après la révocation du jeton et
  l'essai du jeton fin ; cocher sur son tableau de bord les images sans date
  (ADR-016) ; Pixel Agents ;
- fait le 07/12/2026 : Claude Code en 2.1.337, marketplaces figées (R-02) ;
- garder le Mac branché et le capot ouvert pendant les essais qui lancent
  kind : la veille capot fermé coupe les séries (BENCH-012, BENCH-014) ;
- E17-7 : vérifier avec son accord le comportement de `tofu destroy` pour
  `-var-file` et les fichiers sans suffixe `.tfvars`.

### Confirmations demandées à la GATE 2

Décisions du DSI à confirmer, marquées comme telles dans les écarts :

- périmètre bloquant du scan des images (étape 18) : images construites et
  tout ce qui part sur `gcp` bloquent, images tierces locales signalées ;
- StackExchange.Redis 3.4.35 pour le client .NET du cache, par dérogation au
  principe V ; conditions de réouverture à l'écart 93 ;
- même clé KMS pour les deux racines OpenTofu ;
- dérogation à la condition 18 de l'ADR-015 pour le secret du cache (écart
  231) ;
- classe `reported` de Keycloak dans `scan-policy.yaml`, `blocking` quand
  FR-009 est amendé ou que Keycloak sort de 127.0.0.1 (#101) ;
- portée de R-44 : NetworkPolicy de sortie limitée au pod de l'API et règle
  de sortie du VPC ;
- les quotas d'adresses externes et de GPU de R-05, non posés faute
  d'identifiant lu sans `gcloud`.

Tranchées le 2026-12-01 par le DSI, sur délégation de Lucas (« je te le laisse
choisir ») :

- débit visé du critère des 15 minutes : 10 Mbit/s utiles (PRD, section 7).
  Le calcul de D02 donne 8,1 Mbit/s ; 10 laisse environ 20 % de marge ;
- quota régional de 8 vCPU gardé (#116, E14-2, E14-7) : il plafonne le coût
  d'un emballement, et un petit projet sur Autopilot y tient. Il ne bouge que
  par une modification relue de `tofu_quota.rego`, au premier `apply` réel
  d'un utilisateur s'il bloque l'ajout d'un nœud ;
- `offline-standard` devient un contrôle requis après dix runs verts
  consécutifs sur `main`, même règle que `offline-lite` (#114) : un job de 17 à
  22 minutes ne bloque pas la fusion tant qu'il n'a pas fait ses preuves.
  Lucas applique le ruleset avec `scripts/github/apply-settings.sh`.

## Les six phases du MVP

| Phase | Objectif | Rôles | Gate | État |
| --- | --- | --- | --- | --- |
| 0 | Installation et cadrage | DSI, PO | Vision, PRD, constitution validés | Terminée le 15/11/2026 |
| 1 | Benchmarks BENCH-001 à 009, ADR, catalogue daté | BENCH, ARCHI | ADR validés | Terminée le 20/11/2026 (GATE 1) |
| 2 | Golden repo SaaS B2B construit à la main | DEV, OPS, SECU | Démo du golden repo | Terminée le 01/12/2026 (GATE 2) |
| 3 | Template Copier, JSON Schema de la spec v1, schéma C4 | ARCHI, DEV | Génération depuis un exemple de spec | Terminée le 03/12/2026 (GATE 3) |
| 4 | Pipeline de validation blueprint et cible | QA, OPS | Matrice verte | Terminée le 05/12/2026 (GATE 4) |
| 5 | Plugin Claude Code : entretien, génération, validation | ARCHI, DEV, PO | Projet généré de bout en bout | En cours |
| 6 | Acceptation avec une personne extérieure, démo | QA, DOC, DSI | MVP livré | À venir |

## Après le MVP, ordre proposé

1. Cible AWS. Elle révélera ce qui était trop lié à GCP.
2. Cible Azure.
3. Cible on-prem serveurs (Talos ou RKE2) et cloud souverain.
4. Blueprint data platform.
5. Agent comparateur intégré au produit.
6. Les autres idées ci-dessous.

## Idées hors MVP

Gardées ici pour ne pas les perdre. Aucune n'est planifiée.

- Auditeur de projets existants : C4, score sur la même grille, PR de
  correction.
- Agent comparateur pendant l'entretien, avec mesure sur le cluster local et
  ADR.
- Alertes catalogue : une brique devient obsolète, le générateur ouvre une PR
  dans les projets générés.
- Migration de cible en changeant la cible dans la spec.
- Estimation des coûts avant génération (Infracost, dimensionnement on-prem).
- Pack conformité : correspondance RGPD et ISO 27001.
- Badge OpenSSF Scorecard dans le README des projets générés.
- Blueprints data platform, IoT et supervision industrielle, mobile.
- Site de documentation généré par projet.
- Mode démo avec Pixel Agents pour le portfolio et GitHub.
