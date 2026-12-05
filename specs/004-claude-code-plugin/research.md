# Recherche : plugin Claude Code

Spec : [spec.md](spec.md). Plan : [plan.md](plan.md).

Trois recherches du 2026-12-05, en lecture seule, gardées en annexe avec leurs
sources :

| Annexe | Porteur | Sujet |
| --- | --- | --- |
| [R1](research/r1-format-plugin.md) | agent de documentation de Claude Code | format d'un plugin, distribution, évaluations |
| [R2](research/r2-cli-verifications.md) | [DEV] | distribution de la CLI, prérequis, vérifications du projet, origine d'un fichier, premier commit |
| [R3](research/r3-entretien-adr.md) | [ARCHI] | correspondance entretien et spec, hébergement, ADR du projet, hors MVP |

## RS-01. Forme du plugin et distribution

**Décision.** Le plugin vit dans `plugin/` du dépôt de CELIAN, avec
`.claude-plugin/plugin.json`, des skills sous `skills/`, un script `bin/celian`
et ses données sous `data/`. Le dépôt de CELIAN porte la place de marché
(`.claude-plugin/marketplace.json` à sa racine), avec l'entrée du plugin figée
par `sha`. Le manifeste exige la version de Claude Code par `engines`, au
moins 2.1.324, pour le SHA de place de marché.

**Raison.** R1, sections 1, 4 et 5 : `bin/` est ajouté au `PATH` de l'outil
Bash, les données se trouvent par `${CLAUDE_PLUGIN_ROOT}` écrit dans le
Markdown, et la place de marché fige un plugin par `sha`.

**À vérifier au lot 1.** Que le cache d'installation contient tout le dossier
du plugin (R1, section 8, « non trouvé »), et les champs exacts des skills,
sur leur page.

## RS-02. Distribution de la CLI

**Décision.** `bin/celian` tient un clone complet de CELIAN à un SHA figé, sous
`${CLAUDE_PLUGIN_DATA}`, avec un environnement Python installé depuis
`cli/requirements.lock` avec contrôle des empreintes, puis lance
`python -m celian` comme la CI. Le SHA vient de la version du plugin : une
release de CELIAN (étiquette de release-please) se résout en SHA, que le
script compare au SHA écrit dans le plugin par le workflow de release.

**Raison.** La CLI ne marche que depuis un clone Git complet : elle lit le
schéma, le catalogue et le blueprint à côté d'elle, et l'historique pour
`update` (R2, Q1). Un paquet ou `uv tool install` n'a ni ces fichiers ni
l'historique.

**Écarté.** Paquet publié et `uv tool install` depuis Git (R2, Q1).

## RS-03. Prérequis

**Décision.** `plugin/data/prerequisites.yaml` liste les outils du parcours
complet (générer, valider, démarrer, valider GCP sans compte, pousser), avec
leur lien d'installation officiel. `celian doctor` les contrôle avant
l'entretien. Un test compare ce fichier au README de CELIAN.

**Raison.** La liste est éclatée entre plusieurs fichiers, et aucun contrôle ne
couvre tout le parcours avant l'entretien (R2, Q2).

## RS-04. Entretien

**Décision.** `plugin/data/questions.yaml` décrit huit questions, dans cet
ordre : cibles, nom, description, profil, dépôt, propriétaires, projet GCP,
région ; plus trois questions d'hébergement, affichées seulement si une brique
a deux options couvertes. `celian answers <réponses> --out <spec>` traduit les
réponses en spec, de façon déterministe. Le compte GitHub a pour valeur par
défaut celui de `gh` quand il est connecté, sinon aucune (O1, décision du DSI).

**Raison.** R3, D1 et Q1. Licence et langue restent hors MVP (décision de Lucas
du 2026-12-05).

## RS-05. Hébergement

**Décision.** Une table de règles R0 à R4, appliquée par la CLI, donne le mode
de chaque brique et sa raison. Au MVP, aucune brique n'a deux options couvertes :
chaque brique reçoit `managed` avec la raison « seule option couverte ». Le
chemin à deux options se prouve avec un catalogue de test (décision de Lucas du
2026-12-05).

**Raison.** R3, D2 et Q2 : CloudNativePG et le chart Valkey sont `not-covered`.

## RS-06. ADR du projet

**Décision.** Un ADR par champ : cibles avec région, profil, et un par brique
dotée d'un mode d'hébergement (FR-013, O2). Soit 2 ADR pour un projet PC seul,
5 pour GCP seul, 6 pour les deux. Ils vivent dans `docs/adr/` du dépôt généré.
La CLI rend la partie factuelle tirée du catalogue ; l'agent écrit le contexte
et les conséquences. Chaque ADR porte un en-tête YAML qui nomme ses champs ;
`celian adr-check` vérifie les deux sens et que les faits sont ceux du
catalogue.

**Raison.** R3, D3 et D4.

## RS-07. Vérifications et boucle

**Décision.** `celian check <dossier> --json` lance, dans l'ordre : les hooks
du projet (`pre-commit run --all-files`), `task check` (statique et GCP sans
compte), `task test`, puis `task up` dans le profil du rendu, et `adr-check`.
Il rend un résultat par vérification. La boucle : un passage initial, puis
trois tentatives de correction au plus, compteur dans `.git/celian/`.

Codes de sortie : 0 tout passe ; 1 un fichier de l'agent échoue, l'agent
corrige ; 2 environnement (outil absent, mémoire) ; 3 une personne doit agir
(défaut du blueprint, limite atteinte, fichier hors zone modifié). Le code 3
garde le sens qu'il a pour `update`.

**Zone d'écriture de l'agent.** Juste après `generate`, l'arbre du rendu est
enregistré (`git write-tree`). L'agent n'écrit que des fichiers nouveaux sous
`docs/adr/` et, avec l'accord du tech lead, la spec. Tout autre changement rend
le code 3. Un échec des hooks, du statique, des tests ou du démarrage compte
comme un défaut du blueprint ou de l'environnement, jamais comme un fichier à
corriger par l'agent. La configuration des vérifications est hors de la zone
d'écriture, ce qui tient FR-012.

**Raison.** R2, Q3, Q4 et Q5.

**À trancher par [SECU] avant le code.** La CLI ne lance aujourd'hui que `git`,
et un test le tient. `check`, `doctor` et `commit` lancent d'autres outils
(`pre-commit`, `task`). Proposition : une liste fermée de commandes, sans shell,
sans argument venu de l'entretien.

## RS-08. Livraison

**Décision.** `celian commit <dossier>` fait le premier commit seulement si
`check` a rendu `pass` pour l'arbre courant, avec les hooks du projet, sans
`--no-verify`. La création du dépôt GitHub et le push passent par le skill, avec
les droits du tech lead, après sa confirmation explicite (question Q3 du PRD) ;
jamais `--force`.

**Raison.** R2, Q6 ; PRD, question Q3.

**Limite de l'essai.** Les réglages de CELIAN interdisent aux agents
`git remote add` et un push vers une URL : l'essai de bout en bout de la
livraison revient à Lucas.

## RS-09. CI du premier push

**Constat, vérifié par le DSI le 2026-12-05.** `.github/workflows/ci.yml` d'un
projet généré lance `pre-commit run --all-files` sans installer Betterleaks
(`golden/saas-b2b/.github/workflows/ci.yml`), et le hook s'arrête quand l'outil
manque (`tests/tools/betterleaks-hook.sh`). La CI du premier push serait rouge.
CELIAN ne fait jamais tourner la CI d'un rendu (E25-5).

**Décision.** Corriger le workflow rendu, puis le prouver par une partie de
matrice qui rejoue la CI d'un rendu : `pre-commit run --all-files` avec les
seuls outils que cette CI installe.

## RS-10. Durée du parcours

**Constat.** Sur le poste, le statique prend 4 à 5 minutes et `task up` 4 à
16 minutes selon le profil (R2, Q3). Un passage complet en profil standard peut
dépasser les 15 minutes du critère. FR-018 mesure chaque étape ; l'optimisation
n'entre pas dans cette spec, la GATE 6 juge.

## Points non vérifiés, avec leur porteur

| Point | Porteur | Quand |
| --- | --- | --- |
| Cache d'installation complet du plugin | [DEV] | lot 1 |
| Champs exacts des skills et sous-agents | [DEV] | lot 1 |
| Disponibilité générale de `claude plugin eval` | [QA] | lot 1 |
| Liste fermée des commandes lancées par la CLI | [SECU] | avant le code de `check` |
