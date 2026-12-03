# R1, démarrage sur kind : golden, rendus de la matrice, E16 et H3

[OPS], recherche en lecture seule pour le plan de la spec 003, le 2026-12-03.

Code lu dans le worktree `scratchpad/p4/spec` (commit `9ee825e`, au niveau de
`origin/main` `5c6f9c0` plus la spec 003). Les chemins `golden/...` sont ceux du
golden repo, les chemins `blueprints/...` ceux du blueprint ; `{L}` abrège
`{% if 'local' in targets %}local{% endif %}` et `{G}` abrège
`{% if 'gcp' in targets %}gcp{% endif %}`. Les durées viennent de
`gh api repos/Endikk/CELIAN/actions/runs/<id>/jobs` et des journaux
`gh api .../actions/jobs/<id>/logs`, lus le 2026-12-03. Rien n'a été lancé :
ni kind, ni docker, ni interpréteur. Ce qui est déduit du code sans exécution
est marqué « lu, non exécuté ».

## Q1. Comment `e2e-lite-part` et `e2e-standard-part` démarrent le golden

### Enchaînement

- Le job ne tourne que si `changes` conclut `code=true`
  (`.github/workflows/golden-saas-b2b.yml:313-314`, `:398-399`). Quatre parties
  `a` à `d`, `fail-fast: false` (`:317-320`, `:402-405`).
- Étape de test : `task test:e2e` dans `golden/saas-b2b`, avec `PROFILE=lite`
  ou `PROFILE=standard` et `E2E_PART` (`golden-saas-b2b.yml:338-344`,
  `:423-429`).
- `task test:e2e` appelle `local:test-e2e` (`golden/saas-b2b/Taskfile.yml:91-94`),
  qui lance `bash local/tests/e2e/run.sh` (`golden/saas-b2b/local/tasks/local.yml:158-162`).
- `run.sh` choisit la liste de la partie (`local/tests/e2e/run.sh:46-61`),
  refuse de démarrer si le cluster, le conteneur ou le volume du miroir
  existent déjà (`:68-69`, `local/tests/e2e/lib/guard.sh:22-41`), donne aux
  tests un `HOME` jetable (`run.sh:71-75`), et pose un piège qui lance
  `task down` à la sortie (`run.sh:77-82`).
- Aucun appel direct à `task up` dans le workflow : chaque premier test d'une
  partie fait son propre `task up` (ou `task down`), exigence de S34
  (`golden/saas-b2b/tests/static/s34-e2e-parts.sh:12-14`). Les premiers tests
  sont E24, E02, E21 et E22 (`run.sh:46-49`).
- La partie `a` finit par un `task up` à chaud puis `task test:images`
  (E25 à E27), qui demande Trivy et le réseau (`run.sh:106-122`).

### Ce que fait `task up` (`local/tasks/local.yml:61-93`)

Contrôles préalables (`:69`), contrôles du miroir, de la plateforme vendue, de
Flux et de l'identité en standard, des fichiers de l'application (`:70-76`),
puis cluster kind (`:77`), miroir zot (`:78`), Secrets (`:79`), Envoy Gateway
(`:80`), Flux en standard (`:81-82`), construction et chargement des images de
l'API et du front (`:83`), application (`:84`), base (`:85`), base de Keycloak
en standard (`:86-87`), cache (`:88`), Keycloak en standard (`:89-90`), attente
de « prêt » (`:91`), taille du miroir et durée totale (`:92-93`).

### Outils installés

- `bash tests/tools/install.sh "$RUNNER_TEMP/golden-tools"` sans nom d'outil
  (`golden-saas-b2b.yml:326-330`, `:411-415`) : les six outils par défaut,
  `task conftest kubeconform tofu trivy kustomize`
  (`golden/saas-b2b/tests/tools/install.sh:100`), chaque archive vérifiée contre
  `SHA256SUMS`.
- `scripts/ci/install-kind-kubectl.sh` (`golden-saas-b2b.yml:333-336`) : kind à
  la version et à la somme du catalogue (`scripts/ci/install-kind-kubectl.sh:25`,
  `:62-63`, `:83-84`, `catalog/kubernetes-cluster.yaml:12`, 0.33.0), kubectl
  `v1.36.6` à la somme figée dans le workflow (`golden-saas-b2b.yml:22`, `:26`,
  `install-kind-kubectl.sh:85`).
- Pris sur le runner, sans installation : docker, openssl, awk (vérifiés par
  `task up`, `local/scripts/lib/preflight-checks.sh:268`, `:289`, `:332`,
  `:354-355`), jq et git pour E16 (`gcp/tests/e16-configsync-kind.sh:45`).
  Le runner est `ubuntu-26.04`, image `20261129.15.1` (journal du job
  144397319149).

### Provenance des images

- Image du nœud `kindest/node:v1.36.4@sha256:099e0493...`
  (`local/kind/cluster.yaml:32`) et image du miroir
  `ghcr.io/project-zot/zot:v2.1.23@sha256:9d3de83a...` (`local/tasks/local.yml:16`) :
  tirées par le moteur lui-même, hors miroir (`local/mirror/registries:18-19`).
- Images du cluster : par le miroir zot, à la demande, depuis
  `https://index.docker.io`, `https://ghcr.io` et `https://quay.io`
  (`local/mirror/registries:20-22`), via `certs.d` monté dans le nœud
  (`local/kind/cluster.yaml:22-38`). Concrètement : Envoy Gateway et le proxy
  Envoy, Postgres, Valkey, Mailpit (docker.io), Flux (ghcr.io), Keycloak
  (quay.io) (`local/data/statefulset.yaml:58`, `local/data/cache/deployment.yaml:65`,
  `local/mail/deployment.yaml:66`, `local/identity/statefulset.yaml:102`).
- Images de l'application : construites sur le runner par `docker build`, puis
  `kind load docker-image` (`Taskfile.yml:17-19`). Bases tirées directement par
  le moteur : `mcr.microsoft.com/dotnet/sdk` et `aspnet`
  (`src/Api/Dockerfile:14`, `:60`), `node` et `nginx` de docker.io
  (`src/front/Dockerfile:25`, `:65`). `npm ci` et la restauration NuGet
  sortent sur Internet pendant le build.
- Aucun cache entre runs : aucune étape `actions/cache` dans ces jobs
  (`golden-saas-b2b.yml:321-358`, `:406-438`).

### Mémoire et profil

- Le profil est forcé par `PROFILE` (`golden-saas-b2b.yml:341`, `:426`).
- Seuils : lite 2048 Mio, standard 3584 Mio
  (`local/scripts/lib/preflight-checks.sh:63`, `:67`). Le commentaire du
  workflow parle encore de « 2560 MiB » (`golden-saas-b2b.yml:390`) : il a
  vieilli.
- Le moteur du runner déclare 15983 Mio : « Profile: standard, forced by
  PROFILE: the engine declares 15983 MiB, 3584 MiB needed » (journal du job
  144422523308, run 47153866293).

### Preuve que les pods sont prêts et que l'API répond

- Dans `task up` même, l'étape `ready` : `bash local/scripts/app.sh ready`
  (`local/tasks/local.yml:91`). Elle attend le rollout des Deployments `api`
  et `front`, plus `mailpit` en standard (`local/scripts/app.sh:309-317`), puis
  exige un 200 de la passerelle sur `/api/healthz` (`app.sh:318`), sur `/`
  (`:319`) et, en standard, sur `/mail/readyz` (`:323-326`, `:105`). La
  requête passe par `/dev/tcp` vers `127.0.0.1:18080`, sans curl
  (`app.sh:268-279`, attente en boucle `:281-307`).
- Les autres attentes de `task up` : contrôleur Envoy Gateway disponible et
  GatewayClass acceptée (`local/scripts/platform.sh:220-227`), StatefulSet
  `postgres` puis `SELECT 1` authentifié (`app.sh` `database`,
  `local/tasks/local.yml:85`), cache (`local/scripts/cache.sh`, `local.yml:88`),
  StatefulSet `keycloak` en standard (`local/scripts/identity.sh:170`), quatre
  contrôleurs de Flux en standard (`local.yml:81`).
- La route de santé : `/api/healthz`, sonde de vivacité, le processus seul ;
  `/api/readyz` est la sonde de préparation, base et cache joignables
  (`k8s/base/api.yaml:28-29`, `:68-78`).
- Le test qui le vérifie explicitement : E01,
  `local/tests/e2e/e01-up-from-scratch.sh`, partie `a`. Il fait `task down`
  puis `task up`, exige `/api/healthz` en 200 avec `"status":"ok"`
  (`:39-47`), `/api/readyz` en 200 avec base et cache `ok` (`:49-57`), la page
  du front (`:59-67`), et le 404 sous un autre Host (`:72-105`).

## Q2. Le minimum pour un démarrage court dans `blueprint-matrix`

### Ce que fait le job aujourd'hui

Rendu par `celian generate` dans `$RUNNER_TEMP/render`
(`.github/workflows/ci.yml:233-243`), contrôles de chemin
(`ci.yml:247-249`), test de parité (`:251-260`), tests pytest de la
combinaison (`:264-268`). Délai 20 minutes (`ci.yml:178`). Outils :
`conftest kubeconform kustomize tofu trivy betterleaks` (`ci.yml:224`), kind et
kubectl installés mais jamais lancés (`ci.yml:166-174`, `:226-227`). Le rendu
est un dépôt Git sans commit (`cli/src/celian/generate.py:140-141`).

### Ce qui manque pour lancer `task up` sur un rendu

1. **Task** : absent de la liste de `ci.yml:224`. Il suffit de l'ajouter
   (même installeur, `golden/saas-b2b/tests/tools/install.sh`), ou d'appeler
   l'installeur du rendu avec `task kind kubectl`, comme le fait le workflow
   généré (`golden/saas-b2b/.github/workflows/e2e.yml`, étape « Install Task,
   kind, kubectl, Trivy and conftest »).
2. kind 0.33.0 et kubectl 1.36.6 : déjà là (`ci.yml:226`). La version de kind
   du catalogue égale `KIND_VERSION` du rendu (`catalog/kubernetes-cluster.yaml:12`,
   `blueprints/saas-b2b/{L}/scripts/lib/preflight-checks.sh:46`), que les
   contrôles préalables comparent.
3. docker, openssl, awk : fournis par le runner (les jobs du golden ne les
   installent pas et passent, jobs 144397319149 et 144397318932).
4. **Le profil, à forcer pour les rendus lite, ou à corriger dans le
   blueprint.** Lu, non exécuté. Sans `PROFILE`, les contrôles préalables
   choisissent le profil sur la mémoire du moteur : standard dès 3584 Mio
   (`{L}/scripts/lib/preflight-checks.sh:398-411`). Le runner déclare
   15983 Mio, donc un `task up` nu prend standard. Or un rendu lite n'a ni
   `local/scripts/flux.sh`, ni `identity.sh`, ni `local/k8s/standard`, ni
   `local/flux/` (noms conditionnels `profile == 'standard'` dans
   `blueprints/saas-b2b/{L}/`, D8), et `task up` appelle
   `bash local/scripts/flux.sh check` dès que le profil est standard
   (`{L}/tasks/local.yml:72-73`, fichier non templaté, identique au golden).
   `task up` échoue alors avant de créer quoi que ce soit. Ni le `Taskfile.yml`
   rendu ni `preflight.sh` ne fixent le profil du rendu
   (`blueprints/saas-b2b/Taskfile.yml.jinja`, `{L}/scripts/preflight.sh`).
   Le README d'un projet lite dit pourtant `task up` tout court
   (`blueprints/saas-b2b/README.md.jinja:12`). C'est un défaut du blueprint
   au regard du principe VII, pour tout poste qui déclare 3,5 Gio ou plus.
5. Même cause, côté CI du projet généré, lu et non exécuté : un rendu lite
   reçoit `e2e.yml` avec `e2e-standard` et `offline-standard` en
   `PROFILE=standard` et `scan-images` en `SCAN_PROFILE=standard`
   (`blueprints/saas-b2b/.github/workflows/{% if 'local' in targets %}e2e.yml{% endif %}:69-85`,
   `:103-119`, `:150`), et son ruleset exige `e2e-standard` et `scan-images`
   (`blueprints/saas-b2b/.github/rulesets/main.json.jinja:57-69`). Le premier
   est voué à l'échec pour la raison du point 4 ; le second probablement
   (chemin non suivi jusqu'au bout).

### Réutiliser l'existant

- `E2E_PART=a` : trop long pour un démarrage court. Les tests de la partie
  `a` durent 392 à 426 s en lite et 650 à 736 s en standard (Q3), et elle
  finit par `task test:images`, qui demande Trivy et le réseau
  (`run.sh:106-122`).
- Une nouvelle ligne `part_<lettre>` qui reprendrait E01 est refusée par S34 :
  chaque test doit figurer dans une seule partie
  (`golden/saas-b2b/tests/static/s34-e2e-parts.sh:8-10`).
- Ce qui se réutilise tel quel : `task up` (qui attend déjà les pods et
  `/api/healthz`, Q1), E01 (`{L}/tests/e2e/e01-up-from-scratch.sh`, identique
  au golden) et E14 (`{L}/tests/e2e/e14-profile-components.sh`, composants
  attendus et absents selon le profil). Les noms du cluster et du namespace
  suivent `project_name` dans la bibliothèque des tests
  (`{L}/tests/e2e/lib/e2e.sh.jinja:17-31`).
- Pour nommer un pod en cause (FR-015) : `task up` nomme déjà le Deployment
  ou le StatefulSet qui n'arrive pas (`app.sh:315-316`, `platform.sh:221`), et
  E01 nomme la route. Un pod hors de ces attentes n'est pas couvert : une
  liste finale des pods non `Ready`, par namespace et par nom, le couvrirait.

### Un job par rendu ?

Oui, une partie par combinaison. Les ports de la passerelle sont fixes,
`127.0.0.1:18080` et `18443` (`local/kind/cluster.yaml:42-48`,
`local/tasks/local.yml:25-26`), et les contrôles préalables exigent qu'ils
soient libres : deux rendus ne démarrent pas côte à côte sur un runner. En
série dans un même job, les durées s'additionnent (Q3). La spec définit déjà
la partie comme « un contrôle sur une combinaison, avec son propre
résultat » (`specs/003-validation-pipeline/spec.md:179`).

### Proposition de décision (Q2)

Un job `blueprint-start` à trois entrées (`local-lite`, `local-standard`,
`both-lite`), `fail-fast: false`, distinct de `blueprint-matrix` : il rejoue le
rendu (3 à 7 s mesurés, Q3), installe Task, kind et kubectl, puis lance un
script côté CELIAN (par exemple `tests/matrix/short-start.sh`) qui reprend la
garde et le `HOME` jetable de `run.sh`, enchaîne E01 puis E14 du rendu, liste
les pods non prêts, et finit par `task down`. Délai proposé : 30 minutes, sous
les 40 et 45 des parties du golden, à revoir après la première mesure (SC-007).

Avant ce job, trancher le point 4 : soit le blueprint fixe le profil par défaut
d'un rendu lite (le test rouge peut se prouver sans cluster, avec le faux
moteur des tests préalables, `local/tests/preflight/lib/harness.sh`), soit le
démarrage court force `PROFILE=lite` et le défaut part en écart. La première
voie seule tient FR-002 à la lettre (« la commande unique de démarrage
aboutit »). Le point 5 relève de [DEV] et [ARCHI], hors des questions posées,
mais il touche le principe I.

## Q3. Durées mesurées sur les trois derniers runs verts de `main`

Runs `golden-saas-b2b` verts : 47146879312 (`6a5f34a`), 47138320143
(`e6d60bb`), 46914575016 (`4acefcf`). Le run suivant, 47153866293 (`5c6f9c0`),
a échoué sur `e2e-standard-part (c)` (job 144422523308) : `npm ci` a échoué
dans le build du front pendant E21, cause non affichée dans le journal.

### Jobs, en secondes (ordre des runs ci-dessus)

| Job | Durée du job | Étape « Run the tests on kind » ou E16 |
| --- | --- | --- |
| e2e-lite-part (a) | 440, 406, 426 | 430, 397, 416 |
| e2e-lite-part (b) | 383, 425, 474 | 371, 415, 461 |
| e2e-lite-part (c) | 300, 387, 294 | 289, 372, 282 |
| e2e-lite-part (d) | 274, 262, 285 | 265, 253, 276 |
| e2e-standard-part (a) | 754, 665, 744 | 743, 655, 730 |
| e2e-standard-part (b) | 734, 699, 581 | 726, 688, 573 |
| e2e-standard-part (c) | 547, 542, 699 | 530, 525, 687 |
| e2e-standard-part (d) | 361, 346, 449 | 353, 334, 436 |
| gcp-on-kind | 209, 215, 206 | 203, 209, 200 |

Autres étapes : mise en place et checkout 1 à 9 s, « Install Task and
conftest » 3 à 6 s, « Install kind and kubectl » 0 à 1 s.

### Part de la mise en route du cluster et des pods

Les journaux d'un test qui passe ne montrent pas les lignes `Step ...` de
`task up`. Les mesures viennent donc des tests eux-mêmes :

- **`task up` à froid** (runner neuf, sans image ni miroir) : E24, premier
  test de la partie `a`, ne fait qu'un `task up` et deux comparaisons de
  fichiers (`local/tests/e2e/e24-decoy-kubeconfig.sh:47-53`). Lite : 117, 114,
  111 s (jobs 144397319149, 144366584113, 143579024621). Standard : 206, 189,
  202 s (jobs 144397318932, 144366584014, 143579024930). Soit environ 27 % de
  la partie `a` dans les deux profils.
- **Découpage d'un démarrage standard à froid**, seul relevé disponible, dans
  le run en échec (job 144422523308) : preflight 1 s, cluster 40 s, miroir
  8 s, Secrets 1 s, plateforme 13 s, Flux 20 s. Le reste, environ 110 à 125 s
  si l'on retranche ces 83 s des 189 à 206 s d'E24, va aux images, à
  l'application et aux attentes de pods. Pour le lite, aucun découpage n'est
  journalisé ; en supposant le même temps de cluster (déduction), images et
  pods prennent de l'ordre de 60 à 75 s.
- **`task down` puis `task up`, caches du moteur et volume du miroir gardés** :
  E01, lite 87, 85, 86 s ; standard 147, 132, 137 s.
- **`task up` à chaud** : 17 s en lite, 23 s en standard (notes d'E17, jobs
  143579024546 et 143579055017).
- **`task test:images`** : lite 54, 47, 53 s ; standard 97, 83, 103 s.
- Chaque partie paie au moins un démarrage à froid (exigence de S34), donc
  quatre par profil et par run.
- **E16** : du début du script à « the RootSync synced », 168,6 s, 174,8 s et
  165,6 s (jobs 144397209184, 144366501308, 143578906969). Cette phase
  comprend la création du cluster, l'installation de Config Sync, le
  bootstrap et la synchronisation, avec un `reconcileTimeout` de 60 s parce
  que `api` et `front` ne deviennent jamais prêts sur ce cluster
  (`gcp/tests/e16-configsync-kind.sh:190-198`). Les contrôles qui suivent
  prennent environ 32 s, la suppression du cluster 2 à 3 s.

### `blueprint-matrix`, pour comparaison

Runs `ci` 47153866168, 47146879542, 47138319983 : rendu par `celian generate`
3 à 7 s, contrôles de chemin 197 à 477 s, job entier 219 à 503 s.

### Estimation d'une partie de démarrage court

Mise en place, lock, outils et rendu : environ 15 s. E01 sur un runner neuf
équivaut à un `task up` à froid (son `task down` initial n'a rien à retirer) :
environ 115 s en lite, 200 s en standard. E14 ajoute un `task up` à chaud et
ses lectures, 16 à 24 s mesurés en partie `b`. Total estimé : 150 à 165 s en
lite, 240 à 260 s en standard. Estimation, à remplacer par la mesure de
SC-007. Le chemin le plus long du verdict reste `e2e-standard-part (a)`.

## Q4. E16 sur un rendu `gcp-only`

### Le script n'existe pas dans un rendu `gcp-only`

Dans le blueprint, E16 et ses CRD de substitution portent la condition des
deux cibles :
`blueprints/saas-b2b/{G}/tests/{% if 'local' in targets and 'gcp' in targets %}e16-configsync-kind.sh{% endif %}.jinja`
et `{G}/tests/e16/{% if 'local' in targets and 'gcp' in targets %}stub-crds.yaml{% endif %}`.
Le workflow généré `gcp-on-kind.yml` aussi
(`blueprints/saas-b2b/.github/workflows/{% if 'local' in targets and 'gcp' in targets %}gcp-on-kind.yml{% endif %}`).
Raison écrite : E10-10 et E13-7 (`specs/002-blueprint-spec-cli/tasks.md:649`,
`:676`), ADR-023 (`docs/adr/ADR-023-ci-projet-genere.md:52`, `:73`). Le test
`tests/blueprint/test_single_target_no_trace.py:29-32`, `:35-37`, `:64-74` interdit
toute mention de `local/` dans un rendu `gcp` seul. La version du blueprint ne
diffère du golden que par `{{ project_name }}` (diff des deux fichiers, lignes
211 à 301).

### Dépendances d'E16, une par une (golden, `gcp/tests/e16-configsync-kind.sh`)

| Dépendance | Ligne | Couche |
| --- | --- | --- |
| Outils `kind`, `kubectl`, `jq`, `git` sur le PATH | 45 | runner ; dans la CI de CELIAN, kind et kubectl viennent de `scripts/ci/install-kind-kubectl.sh`, qui lit le catalogue |
| Dans le projet généré, kind installé par `tests/tools/install.sh kind`, qui lit `KIND_VERSION` dans `local/scripts/lib/preflight-checks.sh` | `install.sh:88`, `:208-210` | **local** |
| `gcp/tests/static/s33-vendor-sums.sh` | 142 | gcp, sans renvoi à `local/` |
| `local/vendor/gateway-api/standard-install.yaml`, CRD de Gateway API v1.7.0 | 143, 37 | **local** |
| `local/vendor/SHA256SUMS`, somme de ces CRD | 144 | **local** |
| `gcp/vendor/config-sync/config-sync-manifest.yaml` et `images` | 149-150 | gcp |
| `local/kind/cluster.yaml`, pour l'image du nœud | 163 | **local** |
| `gcp/tests/e16/stub-crds.yaml` | 180 | gcp, rendu avec les deux cibles seulement |
| `gcp/k8s/bootstrap` | 189 | gcp |
| Le commit à tester, lu par Config Sync sur l'hôte Git en HTTPS anonyme, dossier `<préfixe>gcp/k8s/prod` | 120-138, 197 | hors dépôt : il faut un commit poussé |
| `git rev-parse HEAD` et `--show-prefix` | 124-125 | un dépôt Git |
| `gcp/k8s/prod` inclut `../../../k8s/overlays/prod`, donc `k8s/base` | `gcp/k8s/prod/kustomization.yaml` | commune, présente en `gcp-only` |
| Images de Config Sync tirées de gcr.io, image du nœud de docker.io, sans miroir | `gcp/vendor/config-sync/images`, 165 | réseau |

### L'obstacle principal n'est pas `local/`

Même débarrassé de ses quatre dépendances locales, E16 fait lire à Config Sync
le dossier `gcp/k8s/prod` d'un commit poussé, en HTTPS et sans identifiant
(l. 128-138, 197). Le golden y arrive parce qu'il est versionné dans CELIAN :
le préfixe est `golden/saas-b2b/` (journaux d'E16 : « synced ... from
golden/saas-b2b/gcp/k8s/prod »). Un rendu `gcp-only` dans `$RUNNER_TEMP/render`
n'est dans aucun commit, et le jeton du job est en lecture seule
(`ci.yml:170-171`). Le CRD de RootSync accepte d'autres sources (`noSSLVerify`,
`sourceType`, `oci`, `gcp/vendor/config-sync/config-sync-manifest.yaml:535-538`,
`:710`, `:919-922`), mais E16 refuse toute URL non HTTPS (l. 132-137), et
changer de source changerait ce qui est prouvé.

### Proposition de décision (Q4)

FR-003 demande deux chantiers, à présenter au DSI :

1. Rendre E16 indépendant de `local/` : CRD de Gateway API et leur somme sous
   `gcp/` (ou dans un dossier commun), image du nœud lue ailleurs que dans
   `local/kind/cluster.yaml`, version de kind de `install.sh` lue ailleurs que
   dans `local/scripts/lib/preflight-checks.sh`. E16, ses CRD de substitution
   et `gcp-on-kind.yml` se rendent alors pour toute cible `gcp`, et l'ADR-023
   se corrige (l. 52, 73).
2. Donner à Config Sync un commit lisible qui contient le rendu `gcp-only`.
   Voie la plus sûre : versionner ce rendu dans CELIAN (par exemple
   `golden/gcp-only/`), tenu à jour comme le golden par le contrôle de
   `golden-render`, et lancer E16 avec `E16_DIR` sur ce dossier. Voie à
   évaluer par [BENCH] : un serveur Git local joignable depuis le nœud kind,
   dont le protocole accepté par git-sync reste à lire dans la documentation
   de Config Sync.

Si ni l'un ni l'autre n'entre dans la phase 4, FR-003 se réécrit sur le
modèle de FR-004 : preuve d'identité, déjà en partie couverte (voir Q5).

## Q5. H3 : la couche `gcp` de `both-lite` et celle du golden

### Ce qui dépend de `profile`

- `copier.yml:49-51` : `profile`, texte, vide par défaut.
- Dans la couche gcp, aucune expression Jinja ne lit `profile`. Les seules
  variables sont `project_name` (113 occurrences), `gcp_project_id` (11),
  `gcp_region` (3), `repository` (2), plus `{{Release.Namespace}}` qui est du
  texte Helm (relevé par `grep -rhoE` sur `blueprints/saas-b2b/{G}`).
- Les noms conditionnels de la couche gcp ne testent que les cibles
  (`'local' in targets and 'gcp' in targets`) : même ensemble de fichiers pour
  `both-lite` et `both-standard`.
- Couche commune que synchronise E16 (`k8s/base`, `k8s/overlays/prod`) : seules
  `project_name` et `'local' in targets` y figurent, et ce dernier ne touche
  que des commentaires (`blueprints/saas-b2b/k8s/base/api.yaml.jinja:6-7`,
  `k8s/base/gateway.yaml.jinja:11`).
- Workflows gcp (`gcp-plan.yml`, `gcp-on-kind.yml`) : aucune expression sur le
  profil.
- Les fichiers hors de la couche `local` où `profile` apparaît dans une
  expression ne concernent que `local/` : `security/scan-policy.yaml.jinja:49`,
  `tests/static/s09-kustomize-versions.sh.jinja:61`,
  `tests/static/s01-image-digests.sh.jinja:41`, `:53`,
  `tests/static/s26-scan-policy.sh.jinja:355`. Le reste des occurrences est
  du texte de commentaire.

### Ce qui diffère réellement

Les exemples de spec ne portent pas les mêmes valeurs. `both-lite.yaml` :
`demo-both`, `celian-demo-both`, `europe-west1`, `celian-owners/example`.
`golden.yaml` : `saas-b2b`, `celian-golden-example`, `europe-west9`,
`celian-owners/saas-b2b` (`schema/examples/valid/both-lite.yaml:4-12`,
`golden.yaml:5-13`). Les fichiers gcp qui lisent ces trois dernières
variables : `gcp/README.md`, `gcp/k8s/bootstrap/root-sync.yaml`,
`gcp/k8s/values/kustomization.yaml`, `gcp/k8s/values/secret-provider-class.yaml`,
`gcp/k8s/values/app-config.yaml`. `project_name` touche en plus presque toute
la couche.

### Conclusion

« Identique » au sens de H3, lu et non exécuté : la couche gcp de `both-lite`
ne dépend pas du profil, et ne diffère du golden que par les quatre valeurs
d'identité de la spec. Elle n'est pas identique octet pour octet avec les
exemples actuels.

### Proposition de décision (Q5)

La preuve fichier par fichier de FR-004 existe déjà pour `gcp-only` et le
golden : `tests/blueprint/test_layer_gcp.py:52-55` compare chaque fichier de
`gcp/` au golden, une fois les valeurs du golden remplacées par celles de la
spec (`:1-11`, `:156-167`). Ajouter `both-lite` à `CASES`
(`both-lite.yaml`, `["local", "gcp"]`, `"lite"`) donne la preuve pour `gcp/`.
Pour `k8s/`, `tests/blueprint/test_layer_common.py:28`, `:71` ne compare que le
rendu du golden : l'étendre à `both-lite` et à `gcp-only`, ou comparer la
sortie de `kubectl kustomize gcp/k8s/prod`, ferme la preuve de ce que Config
Sync synchronise.

## Questions ouvertes et risques

- Défaut lu, non exécuté : un rendu lite sur un poste ou un runner qui
  déclare 3584 Mio ou plus choisit le profil standard et `task up` échoue
  (Q2, point 4). Même cause pour `e2e-standard` dans la CI d'un projet lite
  (Q2, point 5). À confirmer par un test rouge avant de bâtir le démarrage
  court.
- FR-003 tel qu'écrit demande un rendu `gcp-only` dans un commit lisible par
  Config Sync (Q4). Décision du DSI, puis de Lucas si la spec change.
- Chaque partie de démarrage court ajoute un build froid de l'API et du front
  et des tirages depuis docker.io, ghcr.io, quay.io, mcr.microsoft.com,
  npm et NuGet. Le run 47153866293 a déjà échoué sur un `npm ci`. Les limites
  de tirage anonyme de docker.io ne sont pas chiffrées ici : à lire à la
  source avant d'ajouter trois parties par run.
- Le commentaire `golden-saas-b2b.yml:390` (« 2560 MiB ») contredit le seuil
  du code (3584 Mio).
