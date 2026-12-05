# BENCH-018. Langage et framework de l'API du blueprint SaaS B2B

| Champ | Valeur |
| --- | --- |
| Identifiant | BENCH-018 |
| Sujet | Langage et framework de l'API du blueprint SaaS B2B : ASP.NET Core 10 (l'existant), Python avec FastAPI, Python avec Django |
| Statut | brouillon |
| Ouvert le | 2026-12-05 |
| Mis à jour le | 2026-12-05 |
| Auteur | [BENCH] |
| Relecteurs | [SECU] pour les licences et les CVE, [FINOPS] pour les coûts |
| Périmètre | Projet généré sur PC (cluster kind) et sur GCP : la même image d'API sert les deux cibles. Générateur : le coût de bascule (section 7) |
| Choix du PRD | Aucune ligne : le langage vient du brief (« Backend : .NET (version LTS en cours), ASP.NET Core »). Le PRD range « tout SaaS B2B dans une autre stack que .NET et React » hors MVP |
| ADR lié | Aucun : Lucas tranche d'abord sur ce verdict. Un ADR de [ARCHI] suivra une bascule, avec un amendement de la constitution |
| Verdict proposé | A, ASP.NET Core 10 (l'existant) : 92/100, devant C, Django (84), et B, FastAPI (79). Écart de 8 points avec C : il faut au moins quatre crans, de jugement ou de seuil, pour l'inverser (section 8) |

## 1. Contexte

[BENCH] Question posée : en quel langage, et avec quel framework, écrire l'API du blueprint SaaS B2B. Lucas l'a demandé le 2026-12-05 : « Pourquoi pas le faire en python ? regarde le mieux entre Python et DotNet ! ».

[BENCH] Pourquoi maintenant. .NET n'a jamais été benchmarké. Il vient du brief, qui fixe le blueprint « SaaS B2B (.NET, React, Postgres, cache) » et ajoute « Les projets générés restent en .NET / React » [S30]. L'API du blueprint est aujourd'hui en ASP.NET Core 10 : `blueprints/saas-b2b/src/Api/`, ses tests dans `src/Api.Tests/`, son image sur la variante chiseled de l'ADR-018. Le golden repo en est le rendu.

[BENCH] Ce qui en dépend. US-005 et le principe VII : `task up` démarre l'API dans le cluster local, en une commande. ENF-01 : le budget de 900 s du premier lancement. ENF-02 : l'empreinte sur le PC. FR-021 du golden repo : le scan des images construites, au seuil HIGH, où l'image de l'API est de classe bloquante (`security/scan-policy.yaml`) [S29]. ADR-019 : la vérification du jeton RS256 dans l'API. Principes V (gouvernance ouverte d'abord), VI (récent mais éprouvé), VII et VIII.

[BENCH] Ce qu'une bascule toucherait hors du code. La constitution (« Le MVP comprend un seul blueprint (SaaS B2B : .NET, React, Postgres, cache) »), le PRD, qui range hors MVP « tout SaaS B2B dans une autre stack que .NET et React » et pose l'hypothèse « Le persona utilise déjà Claude Code et lit du .NET et du React », et `CLAUDE.md` [S30]. Changer de langage demande donc un amendement de la constitution et une mise à jour du PRD, que Lucas valide. Ce benchmark ne les écrit pas.

[BENCH] Option pressentie : aucune. .NET est l'existant, Python est la question de Lucas. Les trois options sont mesurées par le même script, sur des prototypes écrits pour l'occasion, y compris pour .NET : l'existant ne reçoit pas l'avantage du golden repo dans les mesures.

[BENCH] Hors champ : le front (React reste), le langage de la CLI de CELIAN (Python, BENCH-006), Native AOT pour .NET, les blueprints data d'après le MVP, et tout changement du golden repo ou du blueprint. Cette branche ne touche que `docs/benchmarks/` et `tests/bench/`.

## 2. Options étudiées

[BENCH] Règle de sélection, écrite le 2026-12-05 avant toute mesure : les trois options demandées par le DSI. Pour Python, serveurs d'application retenus sans être comparés entre eux, en un seul processus par pod comme l'API .NET (Kestrel, un processus) : Uvicorn pour FastAPI, sous le même compte que Starlette [S9], et Gunicorn en `gthread` (un worker, 8 threads) pour Django [S18]. L'échelle se fait par réplicas, pas par workers.

| Option | En une phrase | Version examinée | Publiée le | Sources |
| --- | --- | --- | --- | --- |
| A, ASP.NET Core 10 | L'existant : API minimale, Kestrel, JwtBearer, Npgsql, StackExchange.Redis, sur `aspnet:10.0.15-noble-chiseled` | .NET 10.0.15, mêmes paquets que le golden repo | 2026-11-10 | [S1], [S2], [S3] |
| B, Python et FastAPI | FastAPI sur Uvicorn (uvloop, httptools), psycopg 3 et son pool, redis-py, PyJWT, sur distroless Python 3 (Debian 13) | FastAPI 0.165.0, Python 3.13 | 2026-11-18 | [S6], [S21], [S23] |
| C, Python et Django | Django (vues simples et ORM, migrations) sur Gunicorn, psycopg 3, redis-py, PyJWT, même image de base que B | Django 6.1.4, Python 3.13 | 2026-12-02 | [S11], [S12], [S18] |

[BENCH] Versions. Les dépendances Python sont résolues par uv 0.13.10, la version du dépôt (`.github/workflows/ci.yml`), avec `--exclude-newer 2026-11-28T00:00:00Z` : aucune version publiée depuis moins de 7 jours (principe VI). D'où FastAPI 0.165.0 et non 0.165.1 (2026-12-03), Uvicorn 0.54.0 et non 0.55.0 (2026-11-28 à 13:01 UTC) [S6], [S9]. Exception pour Django, admis jusqu'au 2026-12-03 par `--exclude-newer-package` : 6.1.4 est une version de sécurité (sept CVE, dont deux élevées) [S15], l'exception du principe VI. Les listes figées, avec leurs condensats, sont `tests/bench/bench-018/fastapi/requirements.txt` et `tests/bench/bench-018/django/requirements.txt`. Pour .NET, `packages.lock.json` est identique à celui du golden repo (vérifié par `diff`).

[BENCH] Image de base pour Python, choisie le 2026-12-05 avant toute mesure : `gcr.io/distroless/python3-debian13:nonroot`, figée par condensat. Raisons : ni shell ni gestionnaire de paquets, comme le chiseled de l'API .NET (la règle S36 du golden repo l'exige pour l'étape d'exécution) ; utilisateur non root (UID 65532) ; amd64 et arm64 ; Python 3.13 de Debian, avec une image de construction documentée par le projet, `python:3.13-slim-trixie`, pour que les roues correspondent à l'ABI [S23]. Écartées sans mesure complète : `python:3.13-slim` (shell et `apt`, l'équivalent de l'image Ubuntu complète que l'ADR-018 a quittée), Chainguard (non étudié : ses conditions d'accès n'ont pas été lues). `ubuntu/python:3.12-24.04_stable`, image chiseled de Canonical sur la même Ubuntu 24.04 que l'API .NET, est apparue pendant la recherche : elle est mesurée en sensibilité (section 4.4, M9), pas notée.

[BENCH] Options repérées et non étudiées. Flask (12,5 % de l'enquête Stack Overflow 2026 [S5]) : micro-framework sans validation ni OpenAPI natives, plus loin de l'API du golden repo que FastAPI. Django REST Framework et Django Ninja : couches au-dessus de Django, que l'option C n'emploie pas, pour mesurer Django seul. Native AOT pour .NET : hors champ.

## 3. Critères éliminatoires

[BENCH] Seuil de release : 2025-12-05, douze mois avant la vérification. Licences vérifiées sur la liste de l'OSI le 2026-12-05 [S31].

| Option | Licence open source | Ni archivé ni en maintenance | Release de moins de 12 mois | Vérifié le | Résultat |
| --- | --- | --- | --- | --- | --- |
| A | Oui : `dotnet/runtime` et `dotnet/aspnetcore` sous MIT ; Npgsql sous licence PostgreSQL ; StackExchange.Redis et IdentityModel sous MIT [S1], [S2], [S26] | Oui : dépôts non archivés, pushs du 2026-12-05 [S1], [S2] | Oui : 10.0.15 le 2026-11-10 [S3] | 2026-12-05 | Retenue |
| B | Oui : FastAPI et Pydantic sous MIT, Starlette et Uvicorn sous BSD-3-Clause, psycopg sous LGPL-3.0, redis-py et PyJWT sous MIT [S6], [S9], [S10], [S17], [S19] | Oui : dépôts non archivés, pushs du 2026-12-02 au 2026-12-05 | Oui : FastAPI 0.165.0 le 2026-11-18 [S6] | 2026-12-05 | Retenue |
| C | Oui : Django sous BSD-3-Clause, Gunicorn sous MIT (texte du fichier `LICENSE`), psycopg sous LGPL-3.0 [S11], [S17], [S18] | Oui : dépôts non archivés, pushs du 2026-11-12 au 2026-12-05 | Oui : Django 6.1.4 le 2026-12-02 [S11] | 2026-12-05 | Retenue |

[BENCH] Options éliminées : aucune.

## 4. Mesures

### 4.1 Ce qui est mesuré

[BENCH] Seuils d'empreinte écrits le 2026-12-05 à 11:34 UTC, avant toute construction d'image et avant tout test de fumée des prototypes. Ils reprennent ceux de BENCH-016, posés pour la même couche (l'image de l'API), et en ajoutent un pour le processeur sous charge, que BENCH-016 ne mesurait pas. L'API est une couche de la stack : elle se note contre ses propres seuils (deuxième règle de la GATE 1). Chaque option part de 5 et perd un cran par seuil dépassé (règle de `TEMPLATE.md`, section 5.6).

1. Volume compressé de l'image de base de l'étape d'exécution, lu au registre sur linux_amd64 (première règle de la GATE 1), au-delà de 112,5 Mo : 90 s à 10 Mbit/s, soit 10 % du budget de 900 s d'ENF-01. Repris de BENCH-016.
2. Démarrage de l'API jusqu'à « prêt » (médiane de M2) au-delà de 90 s, 10 % du même budget, image déjà chargée dans le nœud. Repris de BENCH-016.
3. Mémoire du conteneur de l'API, la plus haute des deux médianes « au repos » et « après la charge » (M3 et M4), au-delà de 512 Mio, un seizième d'un portable de 8 Gio. Repris de BENCH-016, étendu à la mémoire après la charge.
4. Processeur consommé par l'API pendant la charge fixe (M5), au-delà de 10 s de processeur : la charge envoie 1000 requêtes à 100 requêtes par seconde, soit 10 s, et 10 s de processeur veulent dire qu'un cœur entier du portable reste occupé pendant toute la charge. Seuil nouveau, tiré de la charge elle-même.

[BENCH] La latence (M6) et le débit maximal (M7) ne correspondent à aucun critère de la grille de la section 8 du brief. Ils sont donnés hors grille, pour éclairer la décision, et ne changent aucune note. La taille de l'image construite sur le moteur (M1) sert à la sensibilité.

[BENCH] « Prêt » veut dire : la condition Ready du pod de l'API, dont la sonde de disponibilité appelle `/api/readyz` chaque seconde. Cette route ne répond 200 que si Postgres et Valkey répondent et que la table `notes` existe. Le pod tourne sous le profil `restricted`, avec `readOnlyRootFilesystem`, un utilisateur non root et un `emptyDir` sur `/tmp`, comme `k8s/base/api.yaml` du golden repo, avec les mêmes demandes et limites de ressources pour les trois options.

| ID | Mesure | Unité | Critère alimenté | Script |
| --- | --- | --- | --- | --- |
| M1 | Taille de l'image construite sur le moteur (`docker image inspect`) ; volume compressé de l'image de base lu au registre, par architecture | Mo | Empreinte sur PC | `tests/bench/bench-018-api.sh` |
| M2 | Démarrage : du `kubectl apply` du Deployment de l'API à la condition Ready, image chargée dans le nœud | s | Empreinte sur PC | idem |
| M3 | Mémoire au repos du conteneur de l'API (working set, API Summary du kubelet), de 20 s à 30 s après Ready, médiane de trois échantillons espacés de 5 s | Mio | Empreinte sur PC | idem |
| M4 | Mémoire du conteneur de l'API après la charge fixe, de 5 s à 15 s après la fin de la charge, médiane de trois échantillons | Mio | Empreinte sur PC | idem |
| M5 | Processeur consommé par le conteneur de l'API pendant la charge fixe (écart du compteur `usageCoreNanoSeconds` du kubelet avant et après) | s | Empreinte sur PC | idem |
| M6 | Latence p50 et p99 de la charge fixe : 1000 requêtes `GET /api/notes` avec un jeton valide, 10 connexions, 100 requêtes par seconde, par fortio lancé dans le cluster | ms | Hors grille | idem |
| M7 | Débit maximal : 1000 requêtes `GET /api/notes`, 10 connexions, sans limite de cadence | requêtes/s | Hors grille | idem |
| M8 | Vulnérabilités et composants de l'image construite, par Trivy 0.76.2 avec les options du dépôt | nombre | Sécurité | idem |

### 4.2 Machine de mesure

[BENCH] Relevé par le script dans `versions.tsv`, le 2026-12-05.

| Élément | Valeur |
| --- | --- |
| Modèle | Apple Mac16,7 |
| Processeur | Apple M4 Pro, 14 cœurs |
| Mémoire | 24 Gio |
| Système | macOS 27.2.1 |
| Moteur de conteneurs | OrbStack, Docker Engine 29.8.2, overlay2 |
| Ressources allouées | Machine virtuelle d'OrbStack : 14 CPU, 11,73 Gio |
| Versions mesurées | Trivy 0.76.2, kind 0.33.0, `kindest/node:v1.36.4` figée par condensat, kubectl 1.37.1, fortio 1.77.0 figé par condensat, OpenSSL 4.1.0 ; images de base et dépendances figées dans les Dockerfiles et les fichiers de verrouillage ; fixtures : `postgres:18.7-trixie` et `valkey/valkey:9.1.4-alpine`, les condensats du golden repo |
| Alimentation | Secteur pendant toute la série (`power.tsv`) |
| Horloge | `gdate`, à la nanoseconde affichée |
| Charge parasite | Le cluster kind `saas-b2b` d'une autre session tournait sur le même moteur pendant toute la série (`versions.tsv`, `other_containers`) ; applications de bureau, sessions Claude Code. Le verrou partagé `bench-lock` est pris pendant chaque série et rendu à la fin |

### 4.3 Protocole

[BENCH] Les trois prototypes ont le même contrat, tiré de l'API du golden repo (`golden/saas-b2b/src/Api/`), sans en recopier le code : `GET /api/healthz` ; `GET /api/readyz`, qui répond 200 seulement si la table `notes` existe, si Postgres répond à `SELECT 1` et Valkey à `PING`, chacun en 2 s ; `GET /api/notes` (les 20 dernières notes du `sub`) et `POST /api/notes` (corps JSON limité à 16 Kio, texte de 1 à 500 caractères), derrière un jeton RS256 vérifié contre une clé publique de test (`iss`, `aud`, `exp`, `iat` et `sub` exigés, 30 s de décalage d'horloge). Réglages par l'environnement et par les fichiers des Secrets `db-auth` et `cache-auth`, comme le golden repo. La table se crée en arrière-plan au démarrage, avec reprises : script SQL idempotent sous verrou consultatif pour A et B, `migrate` de Django pour C. Aucun journal par requête dans les trois. Chaque option a sa base de données, pour que les migrations de Django ne trouvent pas une table créée par une autre option.

[BENCH] Différences avec le golden repo, communes aux trois prototypes : une clé publique lue dans un fichier au lieu d'un jeu de clés JWKS lu par HTTP, pas de route `GET /api/notes/{id}` ni de lecture par le cache (le cache ne sert qu'à `readyz`), pas de contrainte `CHECK` en base. Le prototype .NET part du golden repo et garde ses paquets, ses versions et ses réglages de compilation.

1. État de départ : le script construit les trois images (`docker build --target runtime`), relève taille, contenu (export tar, rien n'est lancé), vulnérabilités (Trivy, trois fois) et composants (SBOM). Puis un cluster kind unique, Postgres et Valkey en fixtures, une paire de clés RSA et un jeton tirés par OpenSSL sur le poste. La clé privée est effacée dès le jeton signé ; le jeton passe au cluster par un tube, en Secret, et fortio le lit dans son environnement.
2. Par exécution et par option : `kubectl apply` du Deployment, attente de Ready (une interrogation toutes les 0,2 s), lecture de `/api/healthz`, de `/api/readyz` et de `/api/notes` sans jeton par le proxy de l'API de Kubernetes, 20 notes écrites par fortio (`POST`), 20 s d'attente, trois échantillons de mémoire espacés de 5 s, relevé du compteur de processeur, charge fixe (1000 `GET /api/notes`, 10 connexions, 100 par seconde, `-uniform -nocatchup`), trois échantillons de mémoire de 5 à 15 s après la charge, relevé du processeur 20 s après la charge, puis 10 s de charge à cadence libre pour le débit. Le pod est retiré, 5 s de pause.
3. Une exécution 0 d'échauffement (le nœud décompresse l'image, la table se crée), écartée, puis trois exécutions par option, entrelacées dans l'ordre A, B, C.
4. Fin de M2 : la première lecture de la condition Ready à `True`. La sonde passe chaque seconde : la résolution réelle est de l'ordre de la seconde.
5. Aucun `docker run`, `exec` ni `cp`, aucun curl, wget, python, node ni perl sur le poste : les prototypes tournent dans leurs pods, la charge vient de fortio dans un pod du namespace `bench-load`, sous le profil `restricted`.

[BENCH] Écart au texte de la section 4.1, déclaré : M7 devait compter 1000 requêtes à cadence libre. Le test de fumée (2026-12-05, 11:55 UTC, une exécution par option) a montré que 1000 requêtes durent 45 ms pour A, trop peu pour un débit. M7 tourne donc pendant 10 s. M7 est hors grille : aucune note n'en dépend.

[BENCH] Le SHA-256 du texte de la section 4.1, du titre « 4.1 » jusqu'à la dernière ligne de son tableau (sans la ligne vide qui précède le titre « 4.2 »), est relevé dans le dossier de travail de [BENCH] le 2026-12-05 à 11:34:11 UTC : `a074070143fad64cb9c1228a18c4c25ab24346dcb7f4259a1fd0a2e2479b7460`. Le test de fumée a tourné après, à 11:55 UTC.

Pour refaire la mesure :

```bash
ALLOW_BATTERY=0 BENCH_LOCK=/chemin/vers/un/verrou tests/bench/bench-018-api.sh /chemin/vers/un/dossier/vide
PHASES=bases tests/bench/bench-018-api.sh /chemin/vers/un/autre/dossier/vide
```

[BENCH] `OPTIONS`, `PHASES`, `RUNS`, `IDLE_WAIT`, `BENCH_LOCK`, `ALLOW_BATTERY` et `MIN_BATTERY` règlent l'essai. Le script passe shellcheck 0.11.0 et `bash -n` sous le bash 3.2 de macOS. Les fichiers de verrouillage se régénèrent par les étapes `lock-files`, `lock-file` et `migration-files` des Dockerfiles (`docker build --target <étape> --output type=local,dest=<dossier>`).

[BENCH] Versions du script. Corrigé après le test de fumée : l'extraction du rapport JSON de fortio, que `kubectl logs` mêle aux lignes de stderr, et la lecture du 401, que kubectl prend pour le sien. La série principale a tourné avec cette version. Ajoutés après elle, sans toucher à ce qu'elle mesure : la phase `bases` (M9, M10) et deux colonnes de CVE uniques dans `vulns.tsv`. Les CVE uniques de M8 sont relues dans les rapports JSON de la série par la même expression jq.

### 4.4 Résultats

[BENCH] Série du 2026-12-05, de 12:00:34 à 12:20:10 UTC (`versions.tsv`), sur la machine de la section 4.2, sur secteur. Phase de sensibilité (`PHASES=bases`) de 12:20 à 12:23 UTC, même base de Trivy (mise à jour du 2026-12-05 à 07:03 UTC). Unités : Mo pour 10⁶ octets, Mio pour 2²⁰.

[BENCH] M11, contrat. Douze pods sur douze (quatre par option, échauffement compris) passent Ready sans redémarrage ; `/api/healthz` répond `{"status":"ok"}` ; `/api/readyz` répond `ready` avec `database` et `cache` à `ok` ; `/api/notes` sans jeton reçoit un 401 ; les 20 `POST` répondent 201 ; les 1000 `GET` de la charge fixe et toutes les requêtes à cadence libre répondent 200 (`runs.tsv`, `load.tsv`). Le profil `restricted`, la racine en lecture seule et l'utilisateur non root suffisent aux trois images.

[BENCH] M1, taille et contenu (`images.tsv`, `contents.tsv`, `registry.tsv`, `amd64.tsv`) :

| Mesure | A, ASP.NET Core | B, FastAPI | C, Django |
| --- | --- | --- | --- |
| Image construite sur le moteur, arm64 | 136,6 Mo | 146,5 Mo | 145,2 Mo |
| Image construite pour amd64 (M10, émulée, rien n'est lancé) | 129,2 Mo | 131,6 Mo | 130,4 Mo |
| Base d'exécution compressée, amd64 et arm64 | 56,7 et 52,5 Mo | 22,6 et 22,6 Mo | 22,6 et 22,6 Mo |
| Application et dépendances dans l'image | 5,2 Mo | 73,8 Mo | 72,5 Mo |
| Fichiers hors répertoires | 418 | 4286 | 8138 |
| Shell, gestionnaire de paquets | aucun | aucun | aucun |

[BENCH] M2 à M7, médianes de trois exécutions (une exécution 0 d'échauffement écartée). Pour M3 et M4, chaque exécution donne la médiane de ses trois échantillons, et la médiane et l'écart sont ceux des neuf échantillons, comme dans BENCH-016.

| Mesure | Option | Exécution 1 | Exécution 2 | Exécution 3 | Médiane | Écart |
| --- | --- | --- | --- | --- | --- | --- |
| M2, démarrage (s) | A | 1,60 | 1,58 | 1,61 | 1,60 | 0,03 |
| M2 | B | 1,33 | 1,57 | 1,59 | 1,57 | 0,26 |
| M2 | C | 1,17 | 1,60 | 1,62 | 1,60 | 0,45 |
| M3, mémoire au repos (Mio) | A | 65,1 | 43,3 | 65,7 | 65,1 | 22,5 |
| M3 | B | 51,8 | 51,8 | 62,2 | 51,8 | 10,5 |
| M3 | C | 68,2 | 68,4 | 72,8 | 68,4 | 4,7 |
| M4, mémoire après la charge (Mio) | A | 73,1 | 73,4 | 59,4 | 73,1 | 16,8 |
| M4 | B | 62,4 | 62,5 | 62,3 | 62,4 | 0,4 |
| M4 | C | 72,9 | 73,3 | 72,8 | 72,9 | 5,4 |
| M5, processeur de la charge fixe (s) | A | 1,34 | 1,36 | 1,25 | 1,34 | 0,11 |
| M5 | B | 0,86 | 0,78 | 0,59 | 0,78 | 0,28 |
| M5 | C | 1,01 | 1,15 | 1,17 | 1,15 | 0,17 |
| M6, latence p50 de la charge fixe (ms) | A | 0,53 | 0,56 | 0,55 | 0,55 | 0,03 |
| M6 | B | 0,97 | 0,87 | 0,60 | 0,87 | 0,38 |
| M6 | C | 1,13 | 1,29 | 1,34 | 1,29 | 0,22 |
| M6, latence p99 de la charge fixe (ms) | A | 1,75 | 1,90 | 1,38 | 1,75 | 0,52 |
| M6 | B | 1,40 | 2,00 | 1,52 | 1,52 | 0,60 |
| M6 | C | 2,22 | 1,85 | 1,78 | 1,85 | 0,45 |
| M7, débit à cadence libre (requêtes/s) | A | 39 191 | 30 541 | 37 278 | 37 278 | 8651 |
| M7 | B | 3201 | 3140 | 3213 | 3201 | 74 |
| M7 | C | 1847 | 1712 | 1793 | 1793 | 134 |

[BENCH] Lecture. Les trois options démarrent en 1,6 s, à la résolution de la sonde près, et tiennent sous 75 Mio au repos comme après la charge. La mémoire de A se range en deux paliers (43 et 65 à 76 Mio), comme dans BENCH-016 : sa dispersion dépasse l'écart entre options. M5 couvre la charge fixe et les 20 s qui la suivent, sondes comprises (fenêtre de 23 à 49 s entre les deux relevés, `cpu.tsv`) : à 100 requêtes par seconde sur un pod neuf, A consomme le plus, parce que la compilation à la volée de .NET travaille pendant les premières requêtes. M7 mesure un seul processus par pod : A répartit la charge sur plusieurs cœurs, B et C restent sur un cœur (GIL de CPython). Sous charge libre, la latence p99 de C monte à 11,2 ms (B 5,0 ms, A 1,6 ms).

[BENCH] M8, vulnérabilités de l'image construite. Trois scans par option, identiques entre eux (`vulns.tsv`). Un même CVE se compte une fois dans « CVE uniques », même quand plusieurs paquets le portent.

| Option | Résultats | CVE uniques | HIGH ou CRITICAL uniques | Où | Composants (SBOM) |
| --- | --- | --- | --- | --- | --- |
| A | 32, tous MEDIUM, dont 8 corrigeables | 16 | 0 | `libc6`, `libgcc-s1`, `libstdc++6`, `gcc-14-base`, `openssl`, `libssl3t64` d'Ubuntu 24.04 | 28 : 8 deb, 16 NuGet |
| B | 239 : 40 HIGH, 126 MEDIUM, 66 LOW, 7 UNKNOWN ; 13 corrigeables | 109 | 21, dont 2 corrigeables | Paquets de Debian 13.8 : Python 3.13.5 de Debian, `libexpat1`, `libsqlite3-0`, `libuuid1`, `libncursesw6`, `libssl3t64` ; aucun dans les paquets Python | 63 : 38 deb, 24 PyPI |
| C | 239, identiques à B | 109 | 21, dont 2 corrigeables | Les mêmes paquets Debian ; aucun dans les paquets Python | 50 : 38 deb, 11 PyPI |

[BENCH] Conséquence pour le golden repo : l'image de l'API est de classe bloquante au seuil HIGH [S29]. A passe ce scan. B et C, sur distroless, seraient bloquées par 21 CVE HIGH, dont 19 sans correctif, sauf exceptions de 90 jours au plus.

[BENCH] M9, images de base pour la sensibilité, non notées (`bases.tsv`, `basevulns.tsv`, trois scans identiques par image, linux/amd64, lus au registre) :

| Image | Rôle | Compressée amd64 et arm64 | Trivy : résultats, CVE uniques, HIGH uniques |
| --- | --- | --- | --- |
| `aspnet:10.0.15-noble-chiseled` | Exécution de A | 56,7 et 52,5 Mo | 32 ; 16 ; 0 |
| `distroless/python3-debian13:nonroot` | Exécution de B et C | 22,6 et 22,6 Mo | 239 ; 109 ; 21 |
| `ubuntu/python:3.12-24.04_stable` (chiseled, Canonical, Python 3.12) | Exécution possible pour B et C, non essayée sur kind | 19,9 et 18,1 Mo | 1 ; 1 ; 0 (bibliothèque standard de Go dans `pebble`, MEDIUM, corrigeable) |
| `python:3.13-slim-trixie` | Construction de B et C ; exécution possible | 43,1 et 43,3 Mo | 243 ; 114 ; 19, sans compter le CPython compilé, que Trivy ne voit pas |
| `dotnet/sdk:10.0.404` | Construction de A | 362,8 et 353,6 Mo | non scannée |
| `astral-sh/uv:0.13.10` | Construction de B et C (verrouillage et installation) | 19,9 et 18,6 Mo | non scannée |

[BENCH] Le premier `task up` construit l'image de l'API sur le poste (`local/scripts/app.sh`) : il tire l'image de construction en plus de la base d'exécution. Volume de construction propre à l'API, amd64 : 362,8 Mo pour A, 63,0 Mo pour B et C (`python:3.13-slim` et uv). Ce volume n'entre dans aucun seuil de la section 4.1 ; son effet est écrit dans la sensibilité de la section 8.

[BENCH] M10. Les trois prototypes se construisent aussi pour linux/amd64, sous émulation (`amd64.tsv`) : chaque paquet verrouillé a une version pour cette architecture. L'image amd64 n'est pas lancée.

## 5. Notation par critère

[BENCH] Règles de `TEMPLATE.md` : note entière de 0 à 5, points égaux à note × poids / 5. Les barèmes de sécurité et d'expérience dev ont été écrits après la lecture des résultats de Trivy et du test de fumée, ce qui se déclare ici, comme dans BENCH-016 ; la sensibilité (section 8) dit ce que chaque cran vaut.

### 5.1 Licence et liberté d'usage, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 5/5 | 15 | Tout est permissif et approuvé par l'OSI : MIT pour le runtime, ASP.NET Core, StackExchange.Redis et IdentityModel, licence PostgreSQL pour Npgsql | [S1], [S2], [S26], [S31] |
| B | 4/5 | 12 | MIT et BSD-3-Clause pour le framework, mais psycopg est sous LGPL-3.0 : libre, avec des obligations à la redistribution d'une version modifiée. Réserve mineure : FastAPI peut employer un autre pilote Postgres | [S6], [S9], [S17], [S31] |
| C | 4/5 | 12 | BSD-3-Clause pour Django, MIT pour Gunicorn ; le pilote Postgres que Django exige (psycopg ou psycopg2) est sous LGPL-3.0 | [S11], [S16], [S17], [S18], [S31] |

### 5.2 Gouvernance (fondation, multi-vendeurs), poids 15

[BENCH] Mesure d'appui [S25] : commits humains des 52 dernières semaines (robots exclus) sur la branche principale, et entreprise déclarée par les dix premiers auteurs. `dotnet/aspnetcore` : 2135 commits de 91 auteurs ; parmi les dix premiers, six déclarent Microsoft, quatre ne déclarent rien. `fastapi/fastapi` : 842 commits de 12 auteurs, dont 562 (67 %) par le créateur, qui déclare « FastAPI Cloud ». `django/django` : 861 commits de 68 auteurs ; le premier, 287 commits (33 %), déclare la Django Software Foundation, les suivants Planapple, `@django`, Divio, Torchbox ou rien.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 3/5 | 9 | Projet de la .NET Foundation, mais développé par Microsoft : six des dix premiers auteurs déclarent Microsoft, aucun une autre entreprise. Même situation que l'image de l'ADR-018, aucune nouvelle dérogation au principe V | [S1], [S2], [S25] |
| B | 2/5 | 6 | Aucune fondation : marque détenue par le créateur, deux tiers des commits humains par lui, équipe de sept personnes payées ; Starlette et Uvicorn sous un compte personnel. Le langage, lui, a une gouvernance ouverte (PEP 13, deux membres au plus par employeur) | [S7], [S9], [S22], [S25] |
| C | 4/5 | 12 | Django Software Foundation, conseil de pilotage élu, au moins trois Mergers ; 68 auteurs et plusieurs entreprises. Réserve mineure : Gunicorn est sous un compte personnel, mais il se remplace sans toucher au code de l'API | [S13], [S18], [S22], [S25] |

### 5.3 Maturité et adoption, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 5/5 | 15 | ASP.NET Core 1.0 le 2016-06-27 ; .NET 10 est une LTS ; 19,9 % des répondants de Stack Overflow 2026 | [S3], [S4], [S5] |
| B | 4/5 | 12 | Dépôt créé le 2018-12-08, 18,5 % des répondants de Stack Overflow 2026 ; réserve : toujours en 0.x, et le projet écrit que ses versions mineures portent les changements incompatibles | [S5], [S6], [S8] |
| C | 5/5 | 15 | Première version publique en juillet 2005, versions LTS de trois ans ; 11,3 % des répondants de Stack Overflow 2026 | [S5], [S12], [S32], [S33] |

### 5.4 Activité et maintenance, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 5/5 | 10 | Correctifs mensuels, 10.0.15 le 2026-11-10 ; .NET 10 supporté jusqu'au 2028-11-14 | [S3] |
| B | 5/5 | 10 | Quatre releases de FastAPI du 2026-11-17 au 2026-12-03 ; Starlette, Pydantic et Uvicorn publiés en octobre et novembre 2026 ; Python 3.13 en correctifs de sécurité jusqu'en 2029-10 | [S6], [S9], [S10], [S21] |
| C | 5/5 | 10 | Version de sécurité chaque mois ou presque (dix en douze mois), 6.1.4 le 2026-12-02 ; 5.2 LTS jusqu'en avril 2028, 6.2 LTS prévue jusqu'en avril 2030 | [S12], [S14] |

### 5.5 Sécurité (CVE, réactivité), poids 10

[BENCH] Barème, écrit après la lecture de M8 et avant celle de M9. 5 : aucun résultat de scan dans l'image construite, ni shell ni gestionnaire de paquets. 4 : aucun HIGH ni CRITICAL, ni shell ni gestionnaire de paquets. 3 : des HIGH que le scan du golden repo bloquerait, mais une base mesurée les fait disparaître ; la réserve demande une action (changer de base). 2 : des HIGH sans alternative mesurée. Les avis publiés par les projets en douze mois disent la réactivité ; leur nombre seul ne classe pas, un projet très relu en publie plus.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 4/5 | 8 | 16 CVE MEDIUM, aucune HIGH, ni shell ni gestionnaire de paquets ; passe le scan bloquant du golden repo. ASP.NET Core a publié 35 avis en douze mois (4 critiques, 25 élevés), publiés avec les versions mensuelles ; ceux du 2026-11-10 qui citent la branche 10 donnent 10.0.15 comme version corrigée | M8, [S2], [S3], [S29] |
| B | 3/5 | 6 | 21 CVE HIGH uniques dans les paquets Debian de distroless, que le scan bloquerait ; `ubuntu/python` chiseled n'en a aucune (M9), d'où 3 et non 2. Aucun résultat dans les paquets Python. Avis en douze mois : FastAPI 1, Starlette 5, Pydantic 7, tous corrigés ; PyJWT 21, dont un critique, corrigés en 2.15.0 au plus tard ; cryptography 7, dont un élevé | M8, M9, [S6], [S9], [S10], [S19], [S20] |
| C | 3/5 | 6 | Même base et mêmes résultats que B. Django publie une version de sécurité presque chaque mois : 45 CVE en douze mois, dont sept corrigées par 6.1.4. PyJWT comme B | M8, M9, [S14], [S15], [S19] |

### 5.6 Empreinte sur PC (RAM, CPU, démarrage), poids 10

[BENCH] Seuils de la section 4.1, écrits avant les mesures. Seuil 1 : base compressée amd64 de 56,7 Mo pour A et de 22,6 Mo pour B et C, contre 112,5 Mo. Seuil 2 : démarrage de 1,57 à 1,60 s, contre 90 s. Seuil 3 : mémoire la plus haute de 73,1 Mio (A), 62,4 Mio (B) et 72,9 Mio (C), contre 512 Mio. Seuil 4 : processeur de 1,34 s (A), 0,78 s (B) et 1,15 s (C), contre 10 s. Aucune option ne dépasse un seuil, aucune n'en approche à 10 %.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 5/5 | 10 | Aucun seuil dépassé | M1, M2, M3, M4, M5 |
| B | 5/5 | 10 | Aucun seuil dépassé | M1, M2, M3, M4, M5 |
| C | 5/5 | 10 | Aucun seuil dépassé | M1, M2, M3, M4, M5 |

### 5.7 Portabilité multi-cloud, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 5/5 | 10 | La même image sert kind et GKE, sans code propre à une cible ; construite pour arm64 et amd64 ; sondes en `httpGet`, sans shell | M1, M10, M11, [S24] |
| B | 5/5 | 10 | Idem ; les roues natives (pydantic-core, psycopg-binary, cryptography, uvloop) existent pour les deux architectures, la construction amd64 le prouve ; distroless publie aussi riscv64 | M10, M11, [S23] |
| C | 5/5 | 10 | Idem B | M10, M11, [S23] |

### 5.8 Expérience dev et documentation, poids 10

[BENCH] Barème, écrit après le test de fumée. Trois conditions : (a) le prototype se construit et démarre au premier essai ; (b) le verrouillage des dépendances, avec condensats, se fait avec l'outil livré avec le langage (le SDK pour .NET, pip pour Python) ; (c) le document OpenAPI vient du framework ou d'un paquet de son éditeur. 5 : les trois ; 4 : deux ; 3 : une ; 2 : aucune. L'essai : les trois prototypes de `tests/bench/bench-018/`, écrits le 2026-12-05 par [BENCH] avec la documentation officielle de chaque projet, puis construits et lancés sous le profil `restricted`.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 5/5 | 10 | Construit et démarré sans erreur ; `packages.lock.json` et l'audit NuGet sont natifs ; OpenAPI par `Microsoft.AspNetCore.OpenApi`, paquet de Microsoft, que le golden repo emploie déjà ; types vérifiés à la compilation. Le plus long des trois (362 lignes). Biais déclaré : le prototype part du golden repo | Essai, [S1], [S2] |
| B | 4/5 | 8 | Construit et démarré sans erreur, le plus court (276 lignes), OpenAPI et validation natifs. Le verrouillage avec condensats est passé par uv, un outil tiers, dans une étape dédiée du Dockerfile ; il a aussi fallu accorder l'ABI de la construction à celle de distroless, comme le demande sa documentation | Essai, [S23], [S28], [S34] |
| C | 2/5 | 4 | Aucune des trois : deux constructions en échec (`makemigrations` exige un nom de base, une clé lue à l'import pendant les vérifications de Django), verrouillage par uv comme B, pas d'OpenAPI sans bibliothèque de plus (DRF avec drf-spectacular, ou Django Ninja). S'y ajoutent deux réglages propres au pod durci, trouvés dans la documentation avant tout échec : le socket de contrôle de Gunicorn, dont le chemin par défaut est dans un `$HOME` en lecture seule, et `ALLOWED_HOSTS`, face aux sondes qui appellent l'IP du pod. Les migrations tournent dans un fil d'arrière-plan pour garder `healthz` vivant | Essai, [S16], [S18] |

### 5.9 Coût (managé ou opérationnel), poids 5

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| A | 5/5 | 5 | Aucune licence payante ; mêmes services managés sur GCP pour les trois options, mêmes demandes de ressources du pod | [S1], [S30] |
| B | 5/5 | 5 | Idem. Le débit par pod (M7), plus bas, ne note pas : la section 4.1 le place hors grille | [S6], M7 |
| C | 5/5 | 5 | Idem B | [S11], M7 |

## 6. Grille pondérée

| Critère | Poids | A, ASP.NET Core 10 | B, FastAPI | C, Django |
| --- | --- | --- | --- | --- |
| Critères éliminatoires (section 3) | éliminatoire | passe | passe | passe |
| Licence et liberté d'usage | 15 | 5/5, 15 pts | 4/5, 12 pts | 4/5, 12 pts |
| Gouvernance (fondation, multi-vendeurs) | 15 | 3/5, 9 pts | 2/5, 6 pts | 4/5, 12 pts |
| Maturité et adoption | 15 | 5/5, 15 pts | 4/5, 12 pts | 5/5, 15 pts |
| Activité et maintenance | 10 | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts |
| Sécurité (CVE, réactivité) | 10 | 4/5, 8 pts | 3/5, 6 pts | 3/5, 6 pts |
| Empreinte sur PC (RAM, CPU, démarrage) | 10 | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts |
| Portabilité multi-cloud | 10 | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts |
| Expérience dev et documentation | 10 | 5/5, 10 pts | 4/5, 8 pts | 2/5, 4 pts |
| Coût (managé ou opérationnel) | 5 | 5/5, 5 pts | 5/5, 5 pts | 5/5, 5 pts |
| Total | 100 | 92 / 100 | 79 / 100 | 84 / 100 |

## 7. Coût de bascule, hors grille

[BENCH] La grille de la section 8 du brief note les technologies, pas le travail déjà fait. Ce coût ne change donc aucune note ; il sert à Lucas pour décider. Inventaire fait le 2026-12-05 sur `main` (`8dcec15`), par recherche de `dotnet`, `nuget`, `aspnet`, `csproj`, `mcr.microsoft.com`, `src/Api`, `1654` et des noms de classes C# dans le dépôt. Les chemins sont ceux du golden repo ; le blueprint porte les mêmes fichiers, souvent en `.jinja`.

### 7.1 Ce qui est propre à .NET aujourd'hui

| Zone | Fichiers | Ce qui est propre à .NET | En cas de bascule |
| --- | --- | --- | --- |
| Code de l'API | `src/Api/` : 27 fichiers, dont 2023 lignes de C# | Toute l'API : JwtBearer et le lecteur de clés de l'ADR-019, client StackExchange.Redis de l'ADR-015, Npgsql, `SchemaInitializer`, validation des notes | Réécrire |
| Tests de l'API | `src/Api.Tests/` : 28 fichiers, 2114 lignes de C# | xUnit et `WebApplicationFactory` ; production de `openapi.json` | Réécrire en pytest |
| Construction | `src/Directory.Build.props`, `src/nuget.config`, deux `packages.lock.json`, `src/Api/Dockerfile` (étapes `sdk`, `lock`, `lock-files`, `build`, `test`, `openapi`, `openapi-document`, `publish`, `runtime`) | Mode invariant, fichier de verrouillage en mode verrouillé, audit NuGet bloquant (NU1903, NU1904), image du SDK | Remplacer par un fichier de verrouillage Python avec condensats, un index de paquets fixé, un Dockerfile Python |
| Image d'exécution | ADR-018, règle Renovate de l'ADR-018 (`allowedVersions` en `noble-chiseled`), `api_names` de `policy/renovate_rules.rego` et ses tests, ligne `mcr.microsoft.com` de l'ADR-016 | Image `aspnet` chiseled de Microsoft | Nouvelle image, nouvel ADR. Distroless vient de `gcr.io`, registre que Renovate ne date pas non plus : la dérogation de l'ADR-016 s'étendrait. `ubuntu/python`, sur Docker Hub, serait daté [S30] |
| Contrôles réécrits | S36 (`tests/static/s36-api-runtime.sh`, 225 lignes : image `aspnet` `noble-chiseled`, pas de `RUN`, `InvariantGlobalization`, pas de `TimeZoneInfo`), U01 (`tests/unit/u01-api.sh` : tests dans l'image du SDK, `--update-openapi`, `--update-locks`), partie NuGet de S29 (`nuget.config` et sa source unique) | Règles écrites pour .NET | Réécrire pour Python : image sans shell, verrouillage, index unique |
| Fichiers adaptés | S11 (recherche de `ConfigurationOptions` dans les `.cs`), E07 (modifie `src/Api/Health/HealthEndpoints.cs`), `policy/image_digests_test.rego` (instructions `dotnet publish` et `dotnet run`), `policy/app_workloads_test.rego` (UID 1654), `policy/layer_parity_test.rego` (variables `DOTNET_` refusées), `.betterleaks.toml` (trois fichiers de test `.cs`), `k8s/base/api.yaml` (UID 1654), `local/scripts/app.sh` et `Taskfile.yml` (étapes et U01), `docs/blueprint.md` | Chemins, UID, noms d'étapes | Adapter |
| Contrôles qui tiennent | S20 lit `src/Api/openapi.json` : il tient si l'API Python exporte son document OpenAPI. FastAPI le produit nativement ; Django demande une bibliothèque de plus (DRF avec drf-spectacular, ou Django Ninja). S26 garde sa paire `api` et `src/Api/Dockerfile`. Le scan des images (FR-021) ne change pas de code | | Garder, après vérification |
| Scan des images | `security/scan-policy.yaml` : l'image de l'API est bloquante au seuil HIGH [S29] | L'image chiseled passe (M8 : aucune HIGH) | Avec distroless, 21 CVE HIGH uniques bloquent (M8) : une autre base, ou 21 exceptions de 90 jours au plus à renouveler |
| ADR et recherches | ADR-019 (réglages de JwtBearer, journal du gestionnaire, condition 9), ADR-015 (client StackExchange.Redis, condition 17), ADR-016, ADR-018 ; recherches RS-03, RS-11 et RS-18 de la spec 001 | Décisions écrites pour les bibliothèques .NET | Réviser quatre ADR, en écrire un |
| CELIAN | `cli/src/celian/c4.py` (`API_TECH = ".NET"`), notes de `catalog/cache.yaml` sur le client .NET, constitution, PRD, `CLAUDE.md` | Le schéma C4 généré et le périmètre écrit | Amender la constitution et le PRD (Lucas), adapter le C4 et le catalogue |

### 7.2 Estimation en étapes

[BENCH] Sept étapes, de la taille des étapes du golden repo, pour B comme pour C. Elles suivent la règle du golden repo : construire à la main, puis mettre en template, puis `golden-render`.

1. Décision : ADR de [ARCHI], amendement de la constitution (périmètre du MVP) et du PRD (hors MVP, hypothèse du persona), validés par Lucas.
2. API Python dans le golden repo : réglages, `healthz` et `readyz`, vérification du jeton selon l'ADR-019 (lecture JWKS ou x509, `kid`, rafraîchissement borné), notes et lecture par le cache, création du schéma ; Dockerfile à étapes (tests, OpenAPI, verrouillage, exécution) ; choix de l'image de base, qui doit passer le scan au seuil HIGH.
3. Tests : réécrire les 28 fichiers de `src/Api.Tests/` en pytest, et U01.
4. Contrôles : réécrire S36, U01 et la partie NuGet de S29 ; adapter les neuf fichiers de la ligne « Fichiers adaptés » de la section 7.1 ; règles Renovate pour PyPI et pour la nouvelle image.
5. ADR : réviser ADR-015, ADR-016, ADR-018 et ADR-019, et leurs conditions.
6. Template : rendu du blueprint, `golden-render`, C4 de la CLI, catalogue, documentation du projet généré.
7. Validation : matrice complète, tests sur kind des profils lite et standard, scan des images, relecture [SECU].

[BENCH] En volume : environ 4100 lignes de C# à remplacer (API et tests), trois contrôles à réécrire, neuf fichiers de contrôle, de politique ou de configuration à adapter, quatre ADR à réviser et un à écrire, deux documents de cadrage à amender. Différences entre B et C : B garde S20 sans bibliothèque de plus (OpenAPI natif) et doit écrire sa création de schéma ; C a ses migrations, mais il lui faut une bibliothèque OpenAPI pour S20, et la tenue de son serveur Gunicorn en mode `gthread` se vérifie sous charge. Le prototype de la section 4 ne réduit pas ce travail : il ne couvre ni l'ADR-019 complet, ni la lecture par le cache, ni le TLS du cache sur GCP.

## 8. Verdict proposé

[BENCH] Option proposée : A, ASP.NET Core 10, l'existant, avec 92 points. C, Django, suit à 84 (8 points d'écart), B, FastAPI, à 79.

[BENCH] Pourquoi. L'empreinte ne départage pas : les trois prototypes démarrent en 1,6 s, tiennent sous 75 Mio et consomment moins de 1,5 s de processeur pour 1000 requêtes, loin de chaque seuil. La différence vient d'ailleurs. A garde des licences toutes permissives et une image qui passe le scan bloquant du golden repo (aucune CVE HIGH), quand l'image distroless des deux options Python en porte 21 (M8). B perd sur la gouvernance (aucune fondation, marque détenue par son créateur, deux tiers des commits par lui) et sur la maturité (toujours en 0.x, changements incompatibles annoncés dans les versions mineures). C a la meilleure gouvernance des trois, mais l'essai a demandé le plus de contournements, et Django ne produit pas de document OpenAPI sans bibliothèque de plus, alors que le contrôle S20 du golden repo en lit un.

[BENCH] Hors grille, deux faits pèsent dans le même sens. Le débit d'un pod (M7) est de 37 278 requêtes par seconde pour A, contre 3201 pour B et 1793 pour C, un processus par pod : à trafic égal, Python demande plus de pods. Et la bascule coûte sept étapes, environ 4100 lignes de C# à remplacer, trois contrôles à réécrire et neuf fichiers à adapter, quatre ADR à réviser, plus un amendement de la constitution et du PRD (section 7).

[BENCH] Si Lucas veut Python malgré tout, la grille désigne C, Django, devant B, FastAPI, à condition de changer d'image de base : `ubuntu/python` chiseled, sans CVE HIGH (M9), sur la même Ubuntu 24.04 que l'image .NET et sur Docker Hub, que Renovate sait dater. FastAPI garde pour lui un code plus court, OpenAPI natif et une latence plus basse que Django (M6, M7).

[BENCH] Sensibilité. Un cran ne suffit pas à changer le classement : il faut huit points à C. Trois effets sont plausibles et se cumulent. (1) Si le seuil 1 portait aussi sur l'image de construction, que le premier `task up` tire, A dépasserait 112,5 Mo avec le SDK (362,8 Mo, M9) et perdrait un cran d'empreinte : 90. B et C restent sous le seuil (63,0 Mo). (2) Sur `ubuntu/python`, B et C gagneraient un cran de sécurité : 81 et 86. (3) Si la réserve sur Gunicorn tombait, C passerait à 5 en gouvernance : 89. Les trois ensemble donnent A 90, C 89. Il faudrait un quatrième cran, par exemple un document OpenAPI natif pour C, pour inverser le verdict. Entre B et C, l'écart de 5 points tient à la gouvernance (6 points) : un cran de plus pour B (une fondation, ou une marque transférée) le ramènerait à 2 points.

[BENCH] Gouvernance. A dépend d'un éditeur unique pour son développement, malgré la .NET Foundation, et le principe V demande alors un ADR qui justifie l'écart. Aucun ADR ne l'a fait pour le langage, que le brief imposait. Si Lucas retient A, l'ADR qui suit ce benchmark porte cette justification : licences permissives, LTS de trois ans, image chiseled qui passe le scan, et coût de bascule.

[BENCH] Réserves. Les prototypes sont réduits (section 4.3), un processus par pod pour Python, une seule machine arm64, et l'essai de A part du golden repo. Les comptes de CVE bougent avec la base de Trivy. Prochaine vérification : à .NET 10.0.16, et au plus tard à la sortie de Django 6.2 LTS (avril 2027) [S12], ou si FastAPI passe en 1.0.

[BENCH] Conditions de révision. Rouvrir ce benchmark si l'une de ces conditions se produit : Lucas change l'hypothèse du persona (« lit du .NET et du React ») ou la cible du produit ; Microsoft change la licence de .NET ou d'ASP.NET Core ; FastAPI rejoint une fondation ou passe en 1.0 ; un blueprint data est ouvert après le MVP (son langage relève d'un autre benchmark) ; une image .NET d'exécution sans shell cesse d'être publiée.

[BENCH] Décision de Lucas du 2026-12-05 : A, garder .NET ; ADR-024. Suites si A est retenu : un ADR de [ARCHI] qui fige le langage de l'API et justifie l'écart au principe V ; aucune entrée nouvelle dans `catalog/` ; aucun risque nouveau pour `docs/risques.md`. Si B ou C est retenu : l'ADR, l'amendement de la constitution et du PRD, puis les sept étapes de la section 7.2.

## 9. Limites et biais

| Limite | Effet possible sur le verdict | Ce qui la lèverait |
| --- | --- | --- |
| Prototypes réduits : clé publique dans un fichier au lieu de JWKS, pas de lecture par le cache, pas de TLS vers le cache | Les trois options sont réduites de la même façon ; l'écart réel de mémoire et de démarrage avec une API complète n'est pas mesuré | Mesurer l'API du golden repo et une API Python complète, une fois écrite |
| Un processus par pod pour Python (Uvicorn seul, Gunicorn à un worker et 8 threads) | Le débit de B et C est borné par un cœur (GIL) ; plusieurs workers multiplient la mémoire. La documentation de Gunicorn conseille 2 à 4 workers par cœur [S18] | Mesurer B et C à 2 et 4 workers, mémoire comprise |
| Une seule machine, arm64, et le cluster `saas-b2b` d'une autre session sur le même moteur | Temps et débits propres à ce poste ; charge parasite possible | Relancer le script sur une machine amd64 sans autre cluster |
| fortio et l'API sur le même nœud, sans limite de processeur pour l'API | Sous charge libre (M7), fortio prend du processeur au même nœud ; M7 sous-estime le débit des trois options | Limiter le processeur des deux pods, ou mesurer depuis un second nœud |
| Image de base de Python choisie avant la mesure, et tenue pour représentative | Avec une autre base, la sécurité de B et C changerait (M9) | Construire les prototypes sur `ubuntu/python` et relancer la série |
| Paquet `psycopg[binary]` | La documentation de psycopg préfère l'installation locale en production [S17] ; une installation locale demanderait libpq dans l'image d'exécution | Mesurer avec `psycopg[c]` |
| Base de Trivy datée de la minute | Les comptes de vulnérabilités bougent d'un jour à l'autre (BENCH-016 l'a vu) | Rescanner au moment de l'ADR |
| Trivy ne voit pas un CPython compilé depuis les sources (`python:3.13-slim`) | Le compte de M9 pour cette image ne couvre pas son interpréteur | Un second scanneur |
| Notes de jugement : gouvernance, maturité, expérience dev | Les écarts de la grille en dépendent pour une large part (section 8) | Relecture [SECU] et avis de [ARCHI] |
| Entreprise déclarée sur les profils GitHub | Déclaratif, souvent vide | Liste officielle des mainteneurs par employeur, quand elle existe |
| Licence de CPython : l'OSI liste « Python License, Version 2 », classée « Superseded », sans dire qu'elle est le texte PSF-2.0 de CPython [S31] | La preuve OSI directe manque pour l'interpréteur ; le critère éliminatoire est tenu sur la foi du fichier `LICENSE` de CPython | Lire la page de la PSF sur la licence |
| Compteurs du kubelet mis en cache : la fenêtre de M5 va de 23 à 49 s selon l'exécution | Un relevé plus ancien que la fin de la charge la sous-compterait ; la valeur la plus basse (B, exécution 3, 0,59 s) a la fenêtre la plus courte | Lire le compteur de cgroup du conteneur, ou allonger l'attente après la charge |
| Essai de A parti du golden repo, essais de B et C écrits de zéro | La note d'expérience dev de A profite d'un code déjà éprouvé | Faire écrire les trois prototypes par un rôle qui ne connaît aucun des trois |
| Barèmes de sécurité et d'expérience dev écrits après la lecture de M8 et du test de fumée | Un cran de trop ou de moins sur l'un de ces critères | Relecture [SECU] ; fixer ces barèmes avant les mesures au prochain benchmark |

## 10. Sources

[BENCH] Les trois fichiers de recherche du 2026-12-05 (`CELIAN-recherche/2026-12-05/bench018-*.md`, hors dépôt) ont servi de point de départ. Chaque fait repris ici a été relu à sa source le 2026-12-05. Deux chiffres de la recherche sont corrigés : PyJWT compte 21 avis publiés en douze mois et non 5, et l'enquête retenue est celle de Stack Overflow 2026, qui couvre les trois options, au lieu de celle de 2025.

| ID | URL | Lue le | Ce que la source établit | Officielle |
| --- | --- | --- | --- | --- |
| S1 | <https://github.com/dotnet/runtime> (API GitHub `repos/dotnet/runtime` et `readme`, commit `6d574553`) | 2026-12-05 | MIT ; non archivé, push du 2026-12-05 ; « .NET Runtime is a .NET Foundation project » ; 52 avis publiés depuis le 2025-12-05 (1 critique, 37 élevés) | Oui |
| S2 | <https://github.com/dotnet/aspnetcore> (API GitHub, `security-advisories`, commit `e7fd04c3`) | 2026-12-05 | MIT ; badge .NET Foundation ; 35 avis publiés depuis le 2025-12-05 (4 critiques, 25 élevés, 6 moyens) | Oui |
| S3 | <https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core> | 2026-12-05 | LTS trois ans, STS deux ans ; .NET 10 LTS jusqu'au 2028-11-14 ; correctifs le deuxième mardi du mois ; 10.0.15 le 2026-11-10 | Oui |
| S4 | <https://devblogs.microsoft.com/dotnet/announcing-net-core-1-0/> | 2026-12-05 | ASP.NET Core 1.0 annoncé le 2016-06-27 | Oui |
| S5 | <https://survey.stackoverflow.co/2026/technology/data/web-framework> | 2026-12-05 | Tous répondants (n = 10 281) : ASP.NET Core 19,9 %, FastAPI 18,5 %, Flask 12,5 %, Django 11,3 % | Non : enquête tierce, déclarative |
| S6 | <https://github.com/fastapi/fastapi> (API GitHub : dépôt, `releases`, `security-advisories`) | 2026-12-05 | MIT ; dépôt créé le 2018-12-08 ; 0.165.0 le 2026-11-18, 0.165.1 le 2026-12-03, quatre releases du 2026-11-17 au 2026-12-03 ; un avis élevé en douze mois (GHSA-f56c-v883-vx8r, corrigé en 0.163.2) | Oui |
| S7 | <https://fastapi.tiangolo.com/fastapi-people/> | 2026-12-05 | Équipe de sept membres ; « most of the work has been done by (paid) team members » ; marque FastAPI détenue par son créateur ; aucune fondation ni entreprise nommée | Oui |
| S8 | <https://fastapi.tiangolo.com/deployment/versions/> | 2026-12-05 | Toujours en 0.x ; « Breaking changes and new features are added in "MINOR" versions » ; figer la version testée | Oui |
| S9 | <https://github.com/Kludex/starlette>, <https://github.com/Kludex/uvicorn> (API GitHub) | 2026-12-05 | BSD-3-Clause ; dépôts sous un compte personnel (type `User`) ; Starlette 1.10.0 le 2026-10-24, 5 avis en douze mois (2 élevés) ; Uvicorn 0.55.0 le 2026-11-28 à 13:01 UTC, aucun avis | Oui |
| S10 | <https://github.com/pydantic/pydantic> (API GitHub) | 2026-12-05 | MIT ; 2.14.4 le 2026-11-19 ; 7 avis moyens en douze mois | Oui |
| S11 | <https://github.com/django/django> (API GitHub) et <https://pypi.org/pypi/Django/6.1.4/json> | 2026-12-05 | BSD-3-Clause ; non archivé ; 6.1.4 téléversé le 2026-12-02 à 12:54 UTC | Oui |
| S12 | <https://www.djangoproject.com/download/> | 2026-12-05 | 6.1 : support principal jusqu'en avril 2027, étendu jusqu'en décembre 2027 ; 5.2 LTS jusqu'en avril 2028 ; 6.2 LTS prévue en avril 2027, jusqu'en avril 2030 | Oui |
| S13 | <https://docs.djangoproject.com/en/dev/internals/organization/> | 2026-12-05 | Conseil de pilotage de cinq membres élus après chaque cycle, décision technique contraignante ; au moins trois Mergers et trois Releasers ; la Django Software Foundation, association à but non lucratif, porte les questions juridiques et financières ; aucune limite par employeur écrite | Oui |
| S14 | <https://docs.djangoproject.com/en/dev/releases/security/> | 2026-12-05 | 45 CVE publiées du 2026-02-03 au 2026-12-02, en dix versions de sécurité | Oui |
| S15 | <https://www.djangoproject.com/weblog/2026/dec/02/security-releases/> | 2026-12-05 | 6.1.4, 6.0.11 et 5.2.20 du 2026-12-02 : sept CVE, dont deux élevées (écriture de fichier par `RasterField`, injection SQL dans les lookups `range` et `in`) | Oui |
| S16 | <https://docs.djangoproject.com/en/6.1/ref/databases/> | 2026-12-05 | PostgreSQL 15 et plus ; psycopg 3.1.12+ ou psycopg2 2.9.9+ requis ; pool de connexions avec psycopg seulement | Oui |
| S17 | <https://github.com/psycopg/psycopg> (API GitHub) et <https://www.psycopg.org/psycopg3/docs/basic/install.html> | 2026-12-05 | LGPL-3.0 ; aucun avis ; paquet binaire « recommended for most users », installation locale « the preferred way to install Psycopg for a production site » | Oui |
| S18 | <https://github.com/benoitc/gunicorn> (API GitHub, fichier `LICENSE`) et <https://github.com/benoitc/gunicorn/blob/27.0.1/docs/content/reference/settings.md> | 2026-12-05 | Texte MIT, dépôt sous un compte personnel ; 27.0.1 le 2026-11-12 ; aucun avis ; socket de contrôle par défaut sous `$HOME/.gunicorn` depuis 25.1.0, `--no-control-socket` ; workers conseillés « 2-4 x $(NUM_CORES) » | Oui |
| S19 | <https://github.com/jpadilla/pyjwt> (API GitHub, `security-advisories`) | 2026-12-05 | MIT, compte personnel ; 2.15.1 le 2026-09-28 ; 21 avis publiés depuis le 2025-12-05 (1 critique, 8 élevés), tous corrigés en 2.15.0 au plus tard | Oui |
| S20 | <https://github.com/pyca/cryptography> (API GitHub, `security-advisories`) | 2026-12-05 | 7 avis en douze mois (1 élevé) | Oui |
| S21 | <https://devguide.python.org/versions/> | 2026-12-05 | Python 3.13 en phase « security », fin de vie 2029-10 ; 3.15 sortie le 2026-10-09 | Oui |
| S22 | <https://peps.python.org/pep-0013/> | 2026-12-05 | Conseil de pilotage de CPython : cinq membres, « at most 2 members of the council can work for any single employer » | Oui |
| S23 | <https://github.com/GoogleContainerTools/distroless> (README, `python3/README.md`, `examples/python3-requirements/Dockerfile`, commit `ea457bda`) | 2026-12-05 | Apache-2.0 ; `python3-debian13` en amd64, arm64, riscv64, tags `latest`, `nonroot`, `debug` ; Python 3.13, pas de shell ; image de construction conseillée `python:3.13-slim-trixie` ; chemin `/usr/bin/python` | Oui |
| S24 | Registres lus par `docker buildx imagetools inspect` (index, manifestes, configuration) | 2026-12-05 | Condensats figés dans les Dockerfiles et le script ; volumes compressés par architecture ; `ubuntu/python` : entrée `pebble enter`, utilisateur 584792 ; fortio : entrée `/usr/bin/fortio` | Oui |
| S25 | API GitHub `repos/<dépôt>/stats/contributors` (52 dernières semaines) et `users/<compte>` (champ `company`), pour `dotnet/aspnetcore`, `fastapi/fastapi` et `django/django` | 2026-12-05 | Commits humains (robots exclus) et entreprise déclarée des dix premiers auteurs, détail en section 5.2 | Oui, déclaratif pour l'entreprise |
| S26 | <https://github.com/npgsql/npgsql>, <https://github.com/seredis/StackExchange.Redis> (nouveau nom de `StackExchange/StackExchange.Redis`), <https://github.com/AzureAD/azure-activedirectory-identitymodel-extensions-for-dotnet> (API GitHub) | 2026-12-05 | Licence PostgreSQL, MIT, MIT ; aucun avis pour les deux premiers, un avis élevé en douze mois pour IdentityModel | Oui |
| S27 | <https://github.com/fortio/fortio> (API GitHub et README) | 2026-12-05 | Apache-2.0 ; v1.77.0 le 2026-11-18 ; options `-n`, `-c`, `-qps`, `-uniform`, `-nocatchup`, `-r`, `-json`, `-t`, `-payload`, `-H` | Oui |
| S28 | `.github/workflows/ci.yml` du dépôt (uv 0.13.10) et `uv pip compile --help` | 2026-12-05 | Version d'uv du dépôt ; options `--exclude-newer`, `--exclude-newer-package`, `--generate-hashes` ; l'étape `lock-file` les a employées avec succès | Oui |
| S29 | `golden/saas-b2b/security/scan-policy.yaml` | 2026-12-05 | Seuil HIGH ; images construites par le projet de classe bloquante ; exception de 90 jours au plus | Oui, dépôt |
| S30 | `docs/brief-v1.0.md` (sections 4 et 6), `docs/prd-mvp.md` (hors MVP, hypothèses), `.specify/memory/constitution.md` (2.0.0), `docs/adr/ADR-016-images-sans-date.md`, `docs/adr/ADR-018-image-api.md` | 2026-12-05 | Périmètre du MVP en .NET et React ; persona qui « lit du .NET et du React » ; principes V, VI, VII, VIII ; registres hors Docker Hub non datés par Renovate (lecture de l'ADR-016 du 2026-11-24) ; image chiseled de l'API | Oui, dépôt |
| S31 | <https://opensource.org/licenses> | 2026-12-05 | MIT, BSD-3-Clause, Apache-2.0, LGPL-3.0 et PostgreSQL approuvées par l'OSI ; « Python License, Version 2 » listée, classée « Superseded » | Oui |
| S32 | <https://docs.djangoproject.com/en/6.1/releases/1.0/> | 2026-12-05 | « when Django was first released in July 2005 » | Oui |
| S33 | <https://docs.djangoproject.com/en/dev/internals/release-process/> | 2026-12-05 | LTS : correctifs de sécurité et de perte de données pendant trois ans ; à partir de Django 2028, chaque version reçoit trois ans | Oui |
| S34 | <https://fastapi.tiangolo.com/features/> | 2026-12-05 | Fondé sur OpenAPI et JSON Schema ; Swagger UI et ReDoc inclus par défaut | Oui |

## 11. Relectures

| Relecteur | Porte sur | Date | Avis |
| --- | --- | --- | --- |
| [SECU] | Licences, critères éliminatoires, sécurité, barèmes écrits après les mesures | à venir | Relue par lot de PR (`CLAUDE.md`, « Rythme de livraison ») |
| [FINOPS] | Coût, débit par pod (M7) | à venir | Aucune licence payante ; le débit par pod reste hors grille |

[SECU] Remarques et suite donnée : en attente.

[FINOPS] Remarques et suite donnée : en attente.
