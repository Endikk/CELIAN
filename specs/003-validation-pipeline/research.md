# Recherche : pipeline de validation blueprint et cible

Spec : [spec.md](spec.md). Plan : [plan.md](plan.md).

Quatre recherches du 2026-12-03, en lecture seule, chacune gardée en annexe avec
ses sources (fichier:ligne, id de run, URL datée) :

| Annexe | Porteur | Sujet |
| --- | --- | --- |
| [R1](research/r1-demarrage.md) | [OPS] | démarrage du golden dans la CI, démarrage court, durées, E16, couche `gcp` |
| [R2](research/r2-mise-a-jour.md) | [DEV] | `celian update`, `run_update` de Copier 9.19.1, `_src_path`, `_commit` |
| [R3](research/r3-verdict-liens.md) | [QA] | verdict regroupé, liens morts (D6), appels absents (E14-11) |
| [R4](research/r4-renovate-droits.md) | recherche web | droits de l'app Renovate et de Renovate auto-hébergé |

Ce fichier garde les décisions. Les faits et leurs sources sont dans les annexes.

## RS-01. Démarrage court d'un rendu

**Décision.** Un job de démarrage par rendu (`local-lite`, `local-standard`,
`both-lite`). Chacun installe Task en plus de kind et kubectl, lance la commande
unique de démarrage du rendu, vérifie que chaque pod attendu est prêt et que
l'API répond 200 sur `/api/healthz` à travers la passerelle. Il liste les pods non
prêts en cas d'échec, puis arrête le cluster. Le script vit côté CELIAN, à
`scripts/ci/`, et reprend la garde et le HOME jetable de `local/tests/e2e/run.sh`.

**Raison.** Les ports 18080 et 18443 du rendu sont fixes, donc un cluster par job.
La partie a de `run.sh` dure de 392 à 736 s, scan compris, et S34 interdit de
reprendre E01 dans une partie nouvelle (R1, Q2). L'étape `ready` de `task up`
porte déjà la preuve du rollout et de `/api/healthz` (R1, Q1).

**Ordre de grandeur, pas une mesure.** `task up` à froid dure de 111 à 117 s en
`lite` et de 189 à 206 s en `standard` (E24, trois runs de `main`, R1, Q3). Une
partie de démarrage court est estimée de 150 à 165 s en `lite` et de 240 à 260 s
en `standard`. SC-007 la remplace par la mesure.

**Écarté.** Lancer `task test:e2e` sur chaque rendu (décision de Lucas du
2026-12-03 : démarrage court). Un seul job pour les trois rendus (ports fixes).

## RS-02. Profil d'un rendu `lite` (D23)

**Décision.** Un rendu `lite` démarre toujours en `lite`. `choose_profile` ne
retient `standard` que si le rendu contient le profil `standard` ; dans un rendu
`lite`, `PROFILE=standard` est refusé avec un message qui le dit. Les tâches d'un
rendu `lite` (`app:down`, `access`) n'appellent plus de script `standard`. La CI
rendue d'un projet `lite` n'exige plus de job `standard`.

**Raison.** `choose_profile`
(`blueprints/saas-b2b/.../scripts/lib/preflight-checks.sh:398`) choisit `standard`
dès 3584 Mio, puis `task up` appelle `flux.sh`, que seul le profil `standard` rend.
Un projet `lite` échoue donc sur tout poste qui a assez de mémoire, et sur les
runners de la CI (R1, Q2 ; R3, 3.3 ; relu par le DSI le 2026-12-03). Le
démarrage court de FR-002 ne peut pas passer sans cette correction.

**Écarté.** Forcer `PROFILE=lite` dans le job de démarrage et noter l'écart : le
défaut resterait chez l'utilisateur.

## RS-03. Couche `gcp` de `both-lite` et `gcp-only` (D25)

**Décision, de Lucas, le 2026-12-03.** Preuve d'identité au lieu d'E16 sur
`gcp-only`. `both-lite` et `gcp-only` entrent dans les `CASES` de
`tests/blueprint/test_layer_gcp.py`, qui compare déjà la couche fichier par
fichier aux valeurs de la spec près ; `test_layer_common.py` s'étend à `k8s/`.
`gcp-on-kind`, qui porte E16 sur le golden, entre au ruleset.

**Raison.** E16 n'est pas rendu sans la cible `local`, dépend de quatre fichiers
de `local/`, et Config Sync ne lit qu'un commit poussé en HTTPS anonyme : il
faudrait versionner le rendu `gcp-only` comme un second golden (R1, Q4). Aucune
expression de la couche `gcp` ni de `k8s/` ne lit `profile` (R1, Q5).

**À vérifier par [QA] avant d'exiger `gcp-on-kind`.** Le statut que rend un job
sauté par `if:` pour un contrôle exigé, sur la documentation de GitHub, lu et
daté. `gcp-on-kind` dépend du filtre `changes` de `golden-saas-b2b.yml`.

**Relevé de [QA], 2026-12-03 (T006), incomplet.**

- Lecture de docs.github.com du 2026-12-03 : pas faite. L'agent [QA] de
  l'étape 18 n'avait pas d'outil de lecture web, et `curl` et `wget` lui sont
  interdits. Aucune citation de ce jour n'est donc écrite ici, et rien n'est
  écrit de mémoire.
- Dernière lecture datée dans le dépôt : le 2026-11-23, page
  <https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks>,
  relevé 3 de RS-17 de la spec 001 (`specs/001-golden-repo-saas-b2b/research.md:1309`,
  `:1316`). Il dit, en paraphrase : un job sauté par sa condition `if` rend
  « Success » ; un workflow sauté par un filtre de chemins laisse ses contrôles
  « Pending ». La seule citation exacte gardée est « Avoid requiring workflows
  that can be skipped. »
- Fait lu dans le dépôt, qui corrige la phrase ci-dessus : `gcp-on-kind`
  (`.github/workflows/golden-saas-b2b.yml:471-496`) n'a ni `needs` ni `if:`, et
  le workflow n'a pas de filtre de chemins (`:9-13`). Le job tourne donc sur
  chaque PR, documentation comprise, et ne dépend pas de `changes` (E18-5).
- Conclusion provisoire, à confirmer par la lecture du jour : tel qu'écrit,
  `gcp-on-kind` n'est jamais sauté, donc il ne laisse pas une PR de
  documentation en attente et peut entrer au ruleset sur ce point. Une PR de
  documentation paie alors E16 en entier, et un échec d'E16 (tirages de gcr.io
  et docker.io sans miroir, R1, Q4) la bloque. Le statut d'un job sauté par
  `if:` ne compte que si l'on ajoute `needs: changes` et un `if:` à
  `gcp-on-kind` ; c'est ce point que la lecture du jour doit trancher.

## RS-04. Verdict de la matrice (D24)

**Décision.** Un workflow dédié, `.github/workflows/blueprint-matrix.yml`. Ses
parties sont des jobs explicites, pas une matrice de GitHub :
`matrix-static (<combinaison>)` pour les cinq, `matrix-boot (<combinaison>)` pour
trois, `matrix-update`. Le job de verdict s'appelle `blueprint-matrix`, tourne
avec `if: always()` et appelle `scripts/ci/matrix-verdict.sh` pour chaque partie.
`scripts/ci/e2e-verdict.sh` reçoit un argument de nom : ses messages disent
aujourd'hui « e2e-lite » même quand `e2e-standard` l'appelle. Un test
`tests/ci/matrix-verdict-test.sh` couvre les cas de verdict et la forme du
workflow. `.github/rulesets/main.json` reçoit `blueprint-matrix` et
`gcp-on-kind`.

**Raison.** Un job de matrice ne rend qu'un résultat à `needs`, donc le verdict ne
pourrait pas nommer la partie qui échoue (FR-006 ; R3, 1.1,
`golden-saas-b2b.yml:382`). `ci.yml` n'a aucun filtre de chemins et relance la
matrice sur l'événement `edited` (R3, 1.1, `ci.yml:3-8`). Les étapes communes
passent par des actions composites locales, pour ne pas copier quinze fois les
mêmes installations.

**Filtre.** Le workflow tourne sur chaque PR, sans `paths:` : un contrôle exigé
dont le workflow ne démarre pas resterait en attente et bloquerait la PR. Un job
`changes`, comme celui de `golden-saas-b2b.yml`, dit si la PR touche un fichier
que la matrice vérifie. Le verdict n'est vert sans les parties que dans ce cas,
comme `e2e-verdict.sh` le fait déjà.

**Écarté.** Garder la matrice de GitHub et exiger ses parties une à une : le
dépôt ne le fait jamais (D22, `tests/ci/e2e-split-test.sh`).

## RS-05. `celian update` (D26)

**Décision.**

- `_src_path` vaut `https://github.com/Endikk/CELIAN.git`. Pendant chaque appel à
  Copier, la CLI redirige cette adresse vers son propre clone
  (`url.<clone>.insteadOf`), n'autorise que le protocole `file`
  (`protocol.allow=never`, exception `file`), isole la configuration Git du
  poste, et donne à Copier un cache jetable. Le contrôle de la condition 4 de
  l'ADR-002 devient une égalité de chaînes, sans chemin du poste et sans réseau.
- `_commit` porte le SHA complet (`core.abbrev=no` à la génération). Formes
  acceptées : 40 caractères hexadécimaux, `vX.Y.Z`, `vX.Y.Z-n-g<40 hex>`. Le
  contrôle résout le commit dans le clone, l'égale au `blueprint_sha` de
  `celian.lock.yaml`, vérifie qu'il précède N+1, puis rejoue les gardes de la
  condition 6 sur N et sur N+1.
- Contrat de la commande : [contracts/cli-update.md](contracts/cli-update.md).
  Code de sortie 3 pour « mise à jour écrite, conflits à résoudre », décision du
  DSI qui étend D9 sans le contredire. La CI et la boucle d'agent de la phase 5
  doivent séparer « rien d'écrit » de « écrit, à résoudre » sans lire la sortie.
- La CLI retire `GIT_DIR` de l'environnement de Copier par `local.env(...)` de
  plumbum, comme l'ADR-020 le dit déjà (ligne 61) et comme le code ne le fait
  pas (R2, Q1). Écart corrigé avec la commande.

**Raison.** `run_update` n'accepte pas de `src_path` : l'ancien rendu et le rendu
de comparaison relisent `_src_path` dans le fichier de réponses, et Copier clone
ce chemin avant même de vérifier que le dépôt est propre (R2, Q2,
`_main.py:1423` et `:1500`). La CLI doit donc le contrôler avant tout appel. Sans
`vcs_ref`, Copier prend la dernière étiquette. En conflit, Copier rend 0. Un
fichier que N+1 supprime est effacé même si l'équipe l'a modifié
(`_remove_old_files`, lu et non essayé).

**À prouver par test en rouge.** `core.abbrev=no` donne bien 40 caractères sur les
runners Linux (mesuré avec git 2.54.0 sur le poste seulement). La suppression
silencieuse d'un fichier modifié.

**Écarté.** Le chemin du clone (il expose le poste et casse chez un coéquipier),
un miroir pré-rempli dans le cache de Copier (il dépend de son code interne), un
jeton propre à CELIAN (Copier ne sait pas le cloner). Détail dans R2, Q3.

## RS-06. Épreuve de N à N+1 dans la CI

**Décision.** Le job `matrix-update` clone avec `fetch-depth: 0` et joue deux
volets :

- synthétique : N est le commit testé, N+1 un commit créé dans le job qui réécrit
  une ligne de `Taskfile.yml.jinja`. Le projet généré en N modifie la même ligne
  de `Taskfile.yml` et `README.md`. Attendu : conflit sur `Taskfile.yml`, code 3,
  `README.md` conservé, contrôles statiques verts après la résolution scriptée ;
- réel : de `HEAD^1` à `HEAD`, sans modification. Attendu : code 0.

**Raison.** Le volet synthétique garantit un conflit à chaque PR ; le volet réel
prouve qu'une vraie évolution du blueprint passe. Un clone superficiel fausse la
version que dunamai calcule pour refuser une rétrogradation (R2, Q6).

**Effet de `_skip_if_exists`.** Un fichier de cette liste ne reçoit jamais les
changements de N+1 et ne produit jamais de conflit. Exemple :
`src/front/package.json`, dont les correctifs doivent venir du Renovate du projet,
pas de la mise à jour (R-11, à écrire dans le guide du projet).

**À confirmer par le job.** `HEAD^1` sur un événement `pull_request`, dont le
commit de fusion a deux parents.

## RS-07. Liens morts (D27)

**Décision.** Tout lien relatif d'un rendu mène à un fichier du rendu. Les neuf
renvois en forme de chemin de `docs/blueprint.md` deviennent des liens absolus
vers le dépôt public de CELIAN, à un SHA constant posé une fois dans le gabarit.
Les identifiants (`ADR-NNN`, `RS-NN`, `Exx-yy`) restent, rattachés par la ligne
d'en-tête de `docs/blueprint.md` qui renvoie au dépôt. Test :
`tests/matrix/test_render_links.py`, sur les cinq rendus.

**Raison.** Le golden porte 11 liens relatifs, dont 6 morts : cinq dans
`docs/blueprint.md`, qui partent encore de la racine depuis que D5 a déplacé le
fichier, et une ancre absente dans `gcp/README.md:130` (R3, 2.1). S18 ne les voit
pas : il résout depuis la racine et saute les `../` (`s18-readme.sh:359-361`). Les
renvois en clair sont trop nombreux pour être retirés : 377 fichiers sur 748, dont
1 129 `ADR-NNN` (R3, 2.2). `_commit` ne convient pas comme SHA du lien :
`compare.sh` compare le golden octet à octet.

## RS-08. Appels absents et variables non affectées (D28)

**Décision.** Test `tests/matrix/test_render_calls.py`, sur les cinq rendus, en
trois contrôles : un appel en position de commande mène à un fichier présent ;
chaque script de `tests/scan/` a un appelant ; shellcheck `SC2154` sur le rendu,
lancé dans la partie statique, où shellcheck est installé (E13-9). Correction de
E14-11 : `scan-images.sh`, `e27-pulled-images.sh`, `image-classes.sh` et
`tests/static/fakes/` deviennent conditionnels à `local` ; S26 sort leurs chemins
de sa boucle de présence ; le commentaire de `Taskfile.yml.jinja:23-26` passe
sous `local` ; l'inventaire reçoit `when_targets: [local]` ; l'option `kind` de
`install.sh` cesse de lire un fichier absent.

**Raison.** En `gcp-only`, `scan-images.sh` lit trois variables jamais affectées
et s'arrête sous `set -u` : aucun appel ne vise un fichier absent, donc un test
d'appels seul ne le verrait pas (R3, 3.4). Le contrôle d'appels trouve en plus
sept appels absents dans chaque rendu `lite` (R3, 3.3), que RS-02 corrige.

**Question pour [SECU].** Un projet `gcp-only` ne scanne aucune image (R3, 3.2).
Le verdict de la relecture du lot dit si c'est acceptable.

## RS-09. Renovate (US5)

**Constat, sources dans R4.** L'app Mend hébergée et Renovate auto-hébergé dans
GitHub Actions demandent les mêmes droits d'écriture : contenu, PR, issues,
checks, statuts, workflows. L'app lit en plus l'administration en lecture et
garde des métadonnées chez Mend. L'auto-hébergé demande un jeton : une GitHub
App créée par le propriétaire ou un jeton à grain fin, jamais un PAT classique.

**Décision.** [SECU] rend un verdict écrit avant toute installation. Il relit à
la source les deux points que la recherche web n'a pas établis : la politique de
confidentialité de Mend, et le périmètre réel de `minimumReleaseAge` (R4 le dit
limité à quelques gestionnaires : à confirmer sur docs.renovatebot.com, parce que
le principe VI en dépend). Lucas choisit l'option et l'installe.

## RS-10. Recherche sur le jeton du cache sur GKE (E5a-33)

**Décision de Lucas, le 2026-12-03.** [OPS] cherche, en lecture seule, un
contournement sourcé au secret `cache-auth` sans version tant que le provider
`google` n'a pas `google_memorystore_auth_token`. Rien n'est déployé. La décision
vient avant la GATE 6.

## Points non vérifiés, avec leur porteur

| Point | Porteur | Tâche |
| --- | --- | --- |
| Statut d'un job sauté par `if:` pour un contrôle exigé : lecture du 2026-12-03 pas faite (T006, E18-4) | [QA], avec un outil de lecture web | avant d'ajouter `needs: changes` et un `if:` à `gcp-on-kind` |
| `core.abbrev=no` sur les runners Linux | [DEV] | test rouge de RS-05 |
| Suppression silencieuse par `_remove_old_files` | [DEV] | test rouge de RS-05 |
| `HEAD^1` sur `pull_request` | [QA] | premier run de `matrix-update` |
| Rendus `local-*`, `both-lite` et `gcp-only` de R3 simulés avec awk | [QA] | les tests de RS-07 et RS-08 tournent sur de vrais rendus |
| Politique de confidentialité de Mend, périmètre de `minimumReleaseAge` | [SECU] | verdict de RS-09 |
| Risque réseau de `npm ci` au build du front (run 47153866293) | [OPS] | chaque partie de démarrage ajoute ce risque ; aucune relance aveugle |
