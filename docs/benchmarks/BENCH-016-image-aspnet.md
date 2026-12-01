# BENCH-016. Image d'exécution de l'API .NET

| Champ | Valeur |
| --- | --- |
| Identifiant | BENCH-016 |
| Sujet | Image de base de l'étape `runtime` de `golden/saas-b2b/src/Api/Dockerfile` : `aspnet` Ubuntu, `noble-chiseled`, `noble-chiseled-extra`, Azure Linux distroless |
| Statut | brouillon |
| Ouvert le | 2026-12-01 |
| Mis à jour le | 2026-12-01 |
| Auteur | [BENCH] |
| Relecteurs | [SECU] pour les licences et les CVE, [FINOPS] pour les coûts |
| Périmètre | Projet généré sur PC (cluster kind) et sur GCP : la même image d'API sert les deux cibles |
| Choix du PRD | Aucune ligne propre à l'image. `ROADMAP.md`, « Prochain », point 5 : « Image `aspnet` chiseled pour l'API, qui retirerait 97 paquets Ubuntu : benchmark et ADR » |
| ADR lié | À écrire par [ARCHI] si le DSI retient un changement |
| Verdict proposé | O1, `aspnet:10.0.15` Ubuntu (statu quo) : 87/100, devant O2 `noble-chiseled` (85). Écart de 2 points, qui tient sur un seul cran de sécurité : voir la section 7 |

## 1. Contexte

[BENCH] Question posée : quelle image de base pour l'étape `runtime` du Dockerfile de l'API, qui sert à la fois le cluster kind du PC et GKE.

[BENCH] Pourquoi maintenant. Le scan de l'étape 18 (PR #90) relève 108 composants dans l'image de l'API, dont 97 paquets Debian de l'Ubuntu 24.04 (mesure M5 ci-dessous). `ROADMAP.md` prévoit un benchmark et un ADR pour une image chiseled. Les principes en jeu : V (gouvernance), VI (récent mais éprouvé), VIII (aucun fait de mémoire) et, par l'ADR-016, la montée des images de mcr.microsoft.com, que Renovate ne date pas et que Lucas approuve sur le tableau de bord.

[BENCH] Ce qui en dépend. FR-021 du golden repo (scan des images construites, seuil HIGH dans `golden/saas-b2b/security/scan-policy.yaml`), le profil `restricted` des Pod Security Standards, `readOnlyRootFilesystem`, l'UID 1654 et l'`emptyDir` sur `/tmp` de `k8s/base/api.yaml`, et les sondes `/api/healthz` et `/api/readyz`. L'API est déjà compilée en mode invariant (`InvariantGlobalization` à `true` dans `src/Directory.Build.props`) et n'emploie aucun fuseau horaire (`DateTimeOffset` seulement, `grep` de `TimeZone` vide dans `src/Api`).

[BENCH] Option pressentie : l'image chiseled, nommée par `ROADMAP.md`. Elle est notée comme les autres, avec le même script. L'option A, l'image actuelle, ne reçoit pas non plus d'avantage.

[BENCH] Hors champ : l'image de construction (SDK), l'image du front (nginx), les images tierces du cluster, la signature des images (ENF-03, traitée ailleurs), AOT natif, et tout changement du Dockerfile : cette PR ne touche aucun fichier du golden repo.

## 2. Options étudiées

[BENCH] Règle de sélection, écrite le 2026-12-01 avant toute note. Un candidat devient option s'il est une variante de `mcr.microsoft.com/dotnet/aspnet` en 10.0.15 (la version du Dockerfile ; 10.0.15 est la dernière de la branche 10.0 à la lecture [S13]), publiée pour linux/amd64 et linux/arm64 (Q5), sur un système d'exploitation dont le support couvre la fin de .NET 10 (2028-11-14 [S13]) ou dont l'éditeur ne date pas la fin. Les autres candidats mesurés servent à la sensibilité, sans note.

| Option | En une phrase | Version examinée | Condensat d'index, en place depuis (dotnet/versions) | Sources |
| --- | --- | --- | --- | --- |
| O1 (u0) | `aspnet:10.0.15` sur Ubuntu 24.04, le condensat que fige le Dockerfile | 10.0.15 | `sha256:12b1135f…03586`, entré le 2026-11-18 17:45 UTC ; le tag `10.0.15` désigne aujourd'hui un autre condensat | [S6], [S10], [S14], [S15] |
| O2 (c) | `noble-chiseled` : Ubuntu 24.04 découpé par Chisel, sans shell ni gestionnaire de paquets | 10.0.15-noble-chiseled | `sha256:bcdfe6b8…22712`, entré le 2026-11-24 19:43 UTC | [S1], [S3], [S9], [S12], [S14], [S15] |
| O3 (cx) | `noble-chiseled-extra` : O2 plus ICU et tzdata | 10.0.15-noble-chiseled-extra | `sha256:c8dd08a5…bfc76`, entré le 2026-11-24 19:43 UTC | [S1], [S2], [S14], [S15] |
| O4 (az3) | `azurelinux3.0-distroless` : Azure Linux 3.0 distroless, de Microsoft | 10.0.15-azurelinux3.0-distroless | `sha256:74beeeaa…c91ade`, entré le 2026-11-17 06:02 UTC | [S1], [S4], [S11], [S14], [S15] |

[BENCH] Mesurés pour la sensibilité, non notés, tous en 10.0.15, condensats lus le 2026-12-01 [S15] : `u1`, le condensat que le tag `10.0.15` désigne aujourd'hui (`sha256:aac50cee…`, entré le 2026-11-23 17:19 UTC) ; `cc`, `noble-chiseled-composite` (`sha256:56b3acde…`, 2026-11-24) ; `rc`, `resolute-chiseled`, Ubuntu 26.04 (`sha256:d70c784f…`, 2026-11-24) ; `az4`, `azurelinux4.0-distroless` (`sha256:d703b0b4…`, 2026-11-30 21:32 UTC). Seul `az4` est écarté pour principe VI : ses images pour .NET 10 sont ajoutées au dépôt le 2026-11-18 [S26], soit 13 jours avant la lecture, et Trivy 0.76.2 ne liste pas Azure Linux 4 dans ses systèmes pris en charge [S20].

[BENCH] Candidats repérés et non étudiés. Alpine (`10.0-alpine3.24`, musl, avec shell) : le dossier `src/aspnet/10.0` en porte la variante `alpine3.24` [S15], mais le Dockerfile du golden repo, ses sondes et ses tests sont écrits pour glibc, et un changement de libc sort d'un benchmark d'image de base. Un tag `10.0.15-alpine` n'existe pas (lecture du registre, 2026-12-01) : l'étiquette porte la version d'Alpine. Windows (Nano Server, Server Core) : hors cible.

[BENCH] Tags de la documentation. `distroless.md` écrit `10.0-azurelinux3.0-extra` pour l'image Azure Linux avec ICU [S1] ; le registre répond « not found » à `10.0.15-azurelinux3.0-extra` et connaît `10.0.15-azurelinux3.0-distroless-extra` (lecture du 2026-12-01). Écart de documentation, sans effet sur les options notées.

## 3. Critères éliminatoires

[BENCH] Seuil de release : 2025-12-01, douze mois avant la vérification.

| Option | Licence open source | Ni archivé ni en maintenance | Release de moins de 12 mois | Vérifié le | Résultat |
| --- | --- | --- | --- | --- | --- |
| O1 | Oui : dépôt `dotnet/dotnet-docker` sous MIT [S24], approuvée par l'OSI [S23] ; contenu Ubuntu sous les licences de ses paquets (106 identifiants dans le SBOM, M5) [S6] | Oui : dépôt non archivé, dernier commit le 2026-11-25 [S24] | Oui : 10.0.15 le 2026-11-10 [S13] | 2026-12-01 | Retenue |
| O2 | Oui : MIT pour le dépôt [S24] ; 12 identifiants de licence dans le SBOM, tous libres (M5) ; Chisel est sous AGPL-3.0 mais n'est pas dans l'image [S24] | Oui : `canonical/chisel` et `chisel-releases` non archivés, pushs du 2026-11-18 et du 2026-11-28 [S24] | Oui : 10.0.15 ; Chisel v1.5.1 le 2026-09-29 [S24] | 2026-12-01 | Retenue |
| O3 | Oui : comme O2, plus la licence « ICU » relevée par Trivy (M5) ; son statut à l'OSI n'est pas vérifié | Oui : comme O2 | Oui : 10.0.15 | 2026-12-01 | Retenue |
| O4 | Oui : Azure Linux est « MIT-licensed » [S4] ; dépôt `microsoft/azurelinux` sous MIT, non archivé [S24] | Oui : push du 2026-12-01 ; version 3.0 en service, mais sans date de fin publiée et avec une version 4 qui prend le relais [S17], [S18] | Oui : 10.0.15 ; Azure Linux 3.0.20261116 le 2026-11-17 [S24] | 2026-12-01 | Retenue |

[BENCH] Options éliminées : aucune parmi les quatre notées. `az4` est écartée de la notation par le principe VI (section 2).

[BENCH] Délai de 7 jours (principe VI, ADR-016). Les condensats d'O2 et d'O3 sont entrés dans `dotnet/versions` le 2026-11-24 à 19:43 UTC : ils atteignent 7 jours le 2026-12-01 à 19:43 UTC, après la lecture. Cela ne gêne pas un benchmark, qui ne change aucun fichier du dépôt. Un éventuel changement figerait un condensat lu à ce moment-là, selon la règle de l'ADR-016 (date lue dans `dotnet/versions`, décision du DSI du 2026-11-24).

## 4. Mesures

### 4.1 Ce qui est mesuré

[BENCH] Seuils d'empreinte écrits le 2026-12-01 entre 01:02 et 01:04 UTC, avant la lecture de tout résultat de la série. La série d'images et de scans avait démarré à 01:02:21 UTC, et la série sur kind n'avait pas commencé. Un test de fumée a tourné avant, sur la seule option B (noble-chiseled), entre 00:53 et 00:59 UTC : il a montré un démarrage de quelques secondes, une mémoire au repos de quelques dizaines de Mio et une image de 136 Mo sur le moteur. Aucune valeur n'en est tirée : les seuils sont ceux de BENCH-011 et BENCH-014, posés le 2026-11-20 et repris sans adaptation. Chaque option part de 5 et perd un cran par seuil dépassé (règle de `TEMPLATE.md`, section 5.6). L'image de l'API est une couche de la stack : elle se note contre ses propres seuils (deuxième règle de la GATE 1).

1. Volume compressé de la base de l'image, lu au registre sur linux_amd64 (première règle de la GATE 1), au-delà de 112,5 Mo : 90 s à 10 Mbit/s, soit 10 % du budget de 900 s d'ENF-01. La couche de l'application et l'image du SDK sont les mêmes pour toutes les options et ne comptent pas.
2. Seuil de BENCH-014 sur une image retéléchargée à chaque création du cluster : sans objet. L'API se construit sur le poste (`local/scripts/app.sh`) et `kind load` la charge dans le nœud, sans tirage. Toutes les options reçoivent la même note sur ce seuil, qui ne départage pas.
3. Démarrage de l'API jusqu'à « prêt » (médiane de M1) au-delà de 90 s, 10 % du budget, image déjà chargée dans le nœud.
4. Mémoire du conteneur de l'API au repos (médiane de M2) au-delà de 512 Mio, un seizième d'un portable de 8 Gio. Le manifest de l'API demande 128 Mio et plafonne à 256 Mio (`k8s/base/api.yaml`) : le plafond du manifest se lit à part, dans la sensibilité.

[BENCH] « Prêt » veut dire : la condition Ready du pod de l'API, dont la sonde de disponibilité appelle `/api/readyz`. Cette route ne répond 200 que si la base de données et le cache répondent. Le pod tourne sous le profil `restricted`, avec `readOnlyRootFilesystem`, l'UID 1654 et un `emptyDir` sur `/tmp`, comme `k8s/base/api.yaml`. Une seule différence de manifest : la sonde de disponibilité tourne chaque seconde au lieu de chaque 5 s, pour que la période de la sonde ne quantifie pas le temps mesuré.

| ID | Mesure | Unité | Critère alimenté | Script |
| --- | --- | --- | --- | --- |
| M1 | Démarrage : du `kubectl apply` du Deployment de l'API à la condition Ready, image chargée dans le nœud | s | Empreinte sur PC | `tests/bench/bench-016-image.sh` |
| M2 | Mémoire au repos du conteneur de l'API (working set, API Summary du kubelet), de 20 s à 30 s après Ready, médiane de trois échantillons espacés de 5 s | Mio | Empreinte sur PC | idem |
| M3 | Taille de l'image construite sur le moteur (`docker image inspect`, arm64) ; volume compressé de la base lu au registre, par architecture | Mo | Empreinte sur PC | idem |
| M4 | Vulnérabilités de l'image construite, par sévérité, par Trivy 0.76.2 avec les options du dépôt | nombre | Sécurité | idem |
| M5 | Composants de l'image construite, d'après le SBOM CycloneDX de Trivy : total, paquets deb ou rpm, paquets NuGet | nombre | Sécurité | idem |
| M6 | Contenu du système de fichiers racine (export tar) : shell, gestionnaire de paquets, fuseaux horaires, ICU | oui ou non | Expérience dev, Sécurité | idem |
| M7 | Compatibilité : pod Ready sans redémarrage, `/api/healthz` et `/api/readyz` en 200 | oui ou non | Portabilité, Expérience dev | idem |
| M8 | Vulnérabilités de la base seule, linux/amd64, lue au registre | nombre | Sécurité (sensibilité) | idem |

### 4.2 Machine de mesure

[BENCH] Relevé par le script dans `versions.tsv`, le 2026-12-01.

| Élément | Valeur |
| --- | --- |
| Modèle | Apple Mac16,7 |
| Processeur | Apple M4 Pro, 14 cœurs |
| Mémoire | 24 Gio |
| Système | macOS 27.2.1 |
| Moteur de conteneurs | OrbStack, Docker Engine 29.8.2, buildx 0.37.2, overlay2 |
| Ressources allouées | Machine virtuelle d'OrbStack : 14 CPU, 11,73 Gio |
| Versions mesurées | Trivy 0.76.2, kind 0.33.0, `kindest/node:v1.36.4` figée par condensat, kubectl 1.37.1 ; images de base figées par condensat dans le script ; fixtures : `postgres:18.7-trixie` et `valkey/valkey:9.1.4-alpine`, les condensats du golden repo |
| Alimentation | Sur batterie pendant toute la mesure : 32 % au début de la série 1, 5 % à la fin de la série 2 (`power.tsv`). Voir les limites |
| Horloge | `gdate`, à la nanoseconde affichée |
| Charge parasite | Applications de bureau ouvertes, sessions Claude Code. Le verrou partagé `bench-lock` est pris pendant chaque série et rendu à la fin |

### 4.3 Protocole

1. État de départ : le script construit chaque option à partir de `golden/saas-b2b/src/Api/Dockerfile`, dont il ne change que la ligne `FROM` de l'étape `runtime`, par `docker build --target runtime`, la méthode de `local/scripts/app.sh`. Les couches de l'application et du SDK viennent du cache de construction.
2. Série 1 (2026-12-01, de 01:02 à 01:07 UTC) : phases `static` et `base`, huit options. Pour chacune : construction, export tar du système de fichiers racine (rien n'est lancé), trois scans Trivy de l'image construite, un SBOM, volumes compressés par architecture lus au registre, trois scans de la base seule en linux/amd64. Base de Trivy du 2026-11-30 18:59 UTC.
3. Série 2 (2026-12-01, de 11:13 à 11:23 UTC) : phases `static` et `kind`, quatre options (O1 à O4), refaites avec la base de Trivy du 2026-12-01 07:10 UTC. Un cluster kind unique, Postgres et le cache en fixtures, puis un tour d'échauffement (exécution 0, écartée) et trois exécutions par option, entrelacées dans l'ordre O1, O2, O3, O4, avec 5 s de pause. À chaque exécution : `kubectl apply`, attente de Ready (une interrogation toutes les 0,2 s), lecture de `/api/healthz` et `/api/readyz` par le proxy de l'API de Kubernetes, restarts, puis 20 s d'attente et trois échantillons de mémoire espacés de 5 s.
4. Fin de M1 : la première lecture de la condition Ready à `True`. La sonde passe chaque seconde : la résolution réelle est de l'ordre de la seconde.
5. Aucune commande `docker run`, `exec` ni `cp` : le nœud kind est lancé par `kind create cluster`, retiré par `kind delete cluster`. Les images construites sont retirées en fin de script. Aucun curl, wget, python, node ni perl.

[BENCH] Le SHA-256 du texte de la section 4.1, du titre « 4.1 » jusqu'à la ligne qui précède le titre « 4.2 », est relevé dans le dossier de travail de [BENCH] le 2026-12-01 à 01:03:03 UTC : `603b3eec8965349cde07d1fb109f2fc4c2fc10a8c373cb3f74483a9b36373dea`.
Pour refaire la mesure :

```bash
ALLOW_BATTERY=0 BENCH_LOCK=/chemin/vers/un/verrou tests/bench/bench-016-image.sh /chemin/vers/un/dossier/vide
```

[BENCH] `OPTIONS`, `PHASES`, `RUNS`, `IDLE_WAIT`, `BENCH_LOCK`, `ALLOW_BATTERY` et `MIN_BATTERY` règlent l'essai. Le script refuse de démarrer hors secteur sans `ALLOW_BATTERY=1`. Il passe shellcheck 0.11.0 et `bash -n` sous le bash 3.2 de macOS. Corrigé après deux sorties silencieuses (code 141) dues à un `awk` qui quitte avant la fin de son tube sous `pipefail`, et à un nettoyage qui aurait retiré un réseau `kind` préexistant : les deux sont réparés dans la version commitée. Après la série 2, les manifests ont été répartis en un document par fichier (le hook `check-yaml` l'exige hors de `golden/`), sans changer leur contenu, et un essai de fumée sur l'option O2 (`c`, une exécution, 11:29 UTC) a rendu le même résultat qu'avant. Les manifests des fixtures et de l'API sont dans `tests/bench/bench-016/`.

### 4.4 Résultats

[BENCH] Mesures lancées le 2026-12-01, sur la machine de la section 4.2. Taille et contenu ne dépendent pas de la base de Trivy ; les vulnérabilités, si.

| Mesure | Option | Valeur | Source du chiffre |
| --- | --- | --- | --- |
| M3, image construite (arm64) | O1 / O2 / O3 / O4 | 292,2 / 135,7 / 174,1 / 151,0 Mo | `images.tsv` |
| M3, image construite (arm64), sensibilité | u1 / cc / rc / az4 | 266,3 / 135,3 / 139,0 / 269,0 Mo | série 1 |
| M3, base compressée amd64 | O1 / O2 / O3 / O4 | 104,0 / 56,7 / 72,6 / 63,8 Mo | `registry.tsv` |
| M3, base compressée arm64 | O1 / O2 / O3 / O4 | 99,8 / 52,5 / 68,4 / 59,4 Mo | `registry.tsv` |
| M3, base compressée amd64, sensibilité | u1 / cc / rc / az4 | 97,7 / 56,1 / 57,9 / 100,6 Mo | série 1 |
| M5, composants (total / deb / rpm / NuGet) | O1 | 108 / 97 / 0 / 7 | `sbom.tsv` |
| M5 | O2 | 19 / 8 / 0 / 7 | idem |
| M5 | O3 | 21 / 10 / 0 / 7 | idem |
| M5 | O4 | 23 / 0 / 12 / 7 | idem |
| M5, sensibilité (total) | u1 / cc / rc / az4 | 108 / 19 / 22 / 73 | série 1 |
| M6, shell, gestionnaire de paquets (entrées du tar) | O1 | 3 et 3 | `contents.tsv` |
| M6 | O2 / O3 / O4 | 0 et 0 pour les trois | idem |
| M6, fuseaux horaires, bibliothèques ICU (entrées) | O1 / O2 / O3 / O4 | 1247 et 6 / 0 et 0 / 1246 et 6 / 1859 et 0 | idem |
| M6, fichiers hors répertoires | O1 / O2 / O3 / O4 | 4770 / 409 / 1628 / 2339 | idem |

[BENCH] M4, vulnérabilités de l'image construite. Trois scans par option et par série, tous identiques entre eux. Aucune critique, aucune HIGH, aucune corrigeable (statut `affected` partout).

| Option | Série 2, base du 2026-12-01 07:10 UTC (sert à la notation) | Série 1, base du 2026-11-30 18:59 UTC |
| --- | --- | --- |
| O1 | 40 : 34 MEDIUM, 6 LOW | 24 : 18 MEDIUM, 6 LOW |
| O2 | 8 : 8 MEDIUM, dans `libc6` (6) et `openssl` avec `libssl3t64` (2) | 0 |
| O3 | 9 : les 8 de O2 et 1 LOW dans `libicu74` | 1 : LOW dans `libicu74` |
| O4 | 0 | 0 |
| u1, cc, rc, az4 | non lancées | 24 ; 0 ; 3 MEDIUM (`openssl`) ; 0, sans valeur : Azure Linux 4 n'est pas pris en charge par Trivy [S20] |

[BENCH] Le même système d'exploitation est détecté pour chaque image : `ubuntu 24.04` pour O1 à O3, `azurelinux 3.0` pour O4 (champ `Metadata.OS` des rapports). Les 8 résultats d'O2 sont aussi dans O1, qui en compte 32 de plus, tous dans des paquets que le chiseled ne porte pas (`libgnutls30t64`, `tar`, `dash`, `util-linux`, `libsystemd0`, `libudev1` et autres), à l'exception de `libicu74` qu'apporte l'option `extra`. Trivy ne lit pas les licences d'Azure Linux distroless [S20] : le champ vide d'O4 en M5 n'est pas une absence de licence. La base de Trivy a bougé de 16 résultats pour O1 et de 8 pour O2 en 16 heures : un comptage de vulnérabilités se date à la minute.

[BENCH] M8, base seule en linux/amd64, série 1 : mêmes nombres que l'image construite pour les huit options (24, 24, 0, 1, 0, 0, 3, 0). Le Trivy de l'image arm64 et celui de la base amd64 voient donc les mêmes paquets.

[BENCH] M1 et M2, série 2, médianes de trois exécutions (une exécution 0 d'échauffement écartée) :

| Mesure | Option | Exécution 1 | Exécution 2 | Exécution 3 | Médiane | Écart |
| --- | --- | --- | --- | --- | --- | --- |
| M1 (s) | O1 | 1,81 | 1,83 | 1,86 | 1,83 | 0,05 |
| M1 (s) | O2 | 1,58 | 1,82 | 1,64 | 1,64 | 0,24 |
| M1 (s) | O3 | 1,83 | 1,84 | 1,88 | 1,84 | 0,05 |
| M1 (s) | O4 | 1,41 | 1,81 | 1,63 | 1,63 | 0,40 |
| M2 (Mio), médiane de 3 échantillons par exécution | O1 | 35,0 | 54,0 | 59,2 | 54,0 | 24,3 |
| M2 (Mio) | O2 | 39,6 | 33,7 | 59,4 | 39,6 | 25,7 |
| M2 (Mio) | O3 | 34,5 | 39,3 | 34,7 | 34,7 | 5,5 |
| M2 (Mio) | O4 | 55,4 | 34,3 | 35,0 | 35,0 | 28,1 |

[BENCH] Les médianes de M2 sont celles des neuf échantillons ; l'écart est celui des neuf. Les échantillons se rangent en deux paliers, environ 34 à 40 Mio et 54 à 62 Mio, sans ordre propre à une option : la dispersion d'une option (24 à 28 Mio) dépasse l'écart entre options. M2 ne départage pas.

[BENCH] M7. Pour chaque option, les trois exécutions et l'échauffement : pod Ready sans aucun redémarrage (16 pods sur 16), `/api/healthz` répond `{"status":"ok"}` et `/api/readyz` répond `{"status":"ready","database":"ok","cache":"ok"}`. Le profil `restricted`, `readOnlyRootFilesystem`, l'UID 1654 et l'`emptyDir` de `/tmp` suffisent aux quatre images. Les images chiseled et Azure Linux portent `Config.User` à 1654 et `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=true` ; O1 et O3 ne posent pas cette variable, et l'API n'en dépend pas, `InvariantGlobalization` étant fixé dans son `runtimeconfig` [S9], [S10].

## 5. Notation par critère

[BENCH] Règles de `TEMPLATE.md`. Les barèmes de sécurité et de maturité ont été écrits après la lecture des résultats de la série 1, ce qui se déclare ici : ils sont écrits en dehors de toute connaissance du total, et la sensibilité (section 7) dit ce que chaque cran vaut.

### 5.1 Licence et liberté d'usage, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 4/5 | 12 | Tout est libre. Le SBOM relève 106 identifiants de licence, dont des textes de paquets Debian à auditer (par exemple `Beerware`, `BSD-4-Clause`) : réserve mineure | [S23], [S24], M5 |
| O2 | 5/5 | 15 | 12 identifiants, tous des licences libres courantes (Apache-2.0, GPL, LGPL, MPL-2.0, GFDL, Artistic) ; l'outil AGPL n'est pas dans l'image | [S24], M5 |
| O3 | 4/5 | 12 | Comme O2, plus la licence « ICU », dont le statut à l'OSI n'est pas vérifié | M5 |
| O4 | 4/5 | 12 | Distribution MIT ; Trivy ne lit pas les licences des paquets de l'image distroless, donc non vérifiées une à une | [S4], [S20] |

### 5.2 Gouvernance (fondation, multi-vendeurs), poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 3/5 | 9 | Images de Microsoft sur une base Canonical ; .NET est un projet de la .NET Foundation, mais ces images sont à éditeur unique : 245 des 413 commits des douze derniers mois viennent d'un seul compte. Pas de nouvelle dérogation au principe V : l'image actuelle est déjà de ce type | [S6], [S24] |
| O2 | 3/5 | 9 | Même éditeur, plus les tranches de paquets de Canonical (`chisel-releases`, 6 auteurs en douze mois) | [S3], [S24] |
| O3 | 3/5 | 9 | Comme O2 | [S2], [S24] |
| O4 | 2/5 | 6 | Microsoft pour l'image et pour la distribution, sans second éditeur | [S4], [S24] |

### 5.3 Maturité et adoption, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 5/5 | 15 | Variante par défaut du dépôt, créé en 2015 | [S24] |
| O2 | 4/5 | 12 | Documentée depuis le 2023-10-31, soit un peu plus de trois ans | [S26] |
| O3 | 4/5 | 12 | Variante `extra` depuis le 2024-01-04 | [S26] |
| O4 | 3/5 | 9 | Documentée depuis le 2024-07-17 ; la version 3.0 n'a pas de date de fin publiée, et la version 4 arrive pour .NET 10 le 2026-11-18 | [S26], [S17], [S18] |

### 5.4 Activité et maintenance, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 5/5 | 10 | Reconstruction dans les 12 h d'une base mise à jour et chaque mois ; 3 condensats du tag entre le 2026-11-10 et le 2026-11-30 | [S6], [S14] |
| O2 | 4/5 | 8 | Même politique ; 2 condensats ; dépend aussi de `chisel-releases` (31 commits en douze mois) | [S6], [S14], [S24] |
| O3 | 4/5 | 8 | Comme O2 | [S6], [S14], [S24] |
| O4 | 4/5 | 8 | 2 condensats ; dépôt très actif (2153 commits en douze mois), version 3.0 publiée le 2026-11-17 | [S14], [S24] |

### 5.5 Sécurité (CVE, réactivité), poids 10

[BENCH] Barème, écrit après la série 1. 5 : aucun résultat de scan, ni shell, ni gestionnaire de paquets. 4 : aucun HIGH ni critique, dix résultats au plus, dans des paquets que l'exécution de .NET exige, ni shell ni gestionnaire de paquets ; ou aucun résultat avec une réserve de cycle de vie écrite. 3 : aucun HIGH ni critique, mais plus de dix résultats ou un shell et un gestionnaire de paquets. La note se lit sur la série 2.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 3/5 | 6 | 40 résultats MEDIUM et LOW non corrigeables, 97 paquets deb, un shell et `apt` dans l'image ; le seuil HIGH du dépôt n'est pas franchi | M4, M5, M6 |
| O2 | 4/5 | 8 | 8 résultats MEDIUM dans `libc6` et `openssl`, communs avec O1 ; ni shell ni gestionnaire de paquets ; 19 composants. Zéro résultat à la base de la série 1 : le chiffre bouge avec la base | M4, M5, M6 |
| O3 | 4/5 | 8 | 9 résultats, dont 1 LOW dans `libicu74` que O2 n'a pas | M4, M6 |
| O4 | 4/5 | 8 | Aucun résultat, ni shell ni gestionnaire de paquets, 23 composants ; réserve : version 3.0 sans date de fin publiée, et la page de l'éditeur sur les délais de correctif ne porte plus que sur Azure Linux 4 | M4, [S17], [S19] |

### 5.6 Empreinte sur PC (RAM, CPU, démarrage), poids 10

[BENCH] Seuils de la section 4.1. Seuil 1 : base compressée amd64 au plus 104,0 Mo pour O1, contre 112,5 Mo. Seuil 3 : médianes de 1,63 à 1,84 s contre 90 s. Seuil 4 : médianes de 34,7 à 54,0 Mio contre 512 Mio. Seuil 2 sans objet. Aucune option ne dépasse un seuil. O1 est à moins de 10 % du seuil 1 (92 %) : ses deux notes possibles sont écrites dans la section 7.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 5/5 | 10 | Aucun seuil dépassé | M1, M2, M3 |
| O2 | 5/5 | 10 | Aucun seuil dépassé | M1, M2, M3 |
| O3 | 5/5 | 10 | Aucun seuil dépassé | M1, M2, M3 |
| O4 | 5/5 | 10 | Aucun seuil dépassé | M1, M2, M3 |

### 5.7 Portabilité multi-cloud, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 5/5 | 10 | Index publié pour amd64 et arm64 ; la même image sert kind et GKE, sans code propre à une cible | M3, [S15] |
| O2 | 5/5 | 10 | Idem ; les sondes sont en `httpGet`, sans `exec`, donc sans shell | M3, M7, [S15] |
| O3 | 5/5 | 10 | Idem | M3, M7, [S15] |
| O4 | 5/5 | 10 | Idem ; pods Ready sous kind | M3, M7, [S15] |

### 5.8 Expérience dev et documentation, poids 10

[BENCH] Essai qui fonde la note : le Dockerfile du golden repo, avec la seule ligne `FROM` changée, construit les quatre options sans autre modification ; `USER $APP_UID` et `ENTRYPOINT ["dotnet", "Api.dll"]` en forme `exec` suffisent ; aucun test ni script du golden repo ne lance `kubectl exec` dans le pod de l'API (recherche dans `local/tests`, `local/scripts` et `tests/`, sans résultat). Sans shell, le débogage passe par un conteneur éphémère (`kubectl debug`), stable depuis Kubernetes 1.25 [S21]. La documentation de Microsoft est à jour (dernier commit du dépôt le 2026-11-25).

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 5/5 | 10 | Shell et `apt` dans l'image : rien à changer dans les habitudes | M6 |
| O2 | 4/5 | 8 | Drop-in sans autre changement, mais ni shell ni `apt` : le débogage passe par `kubectl debug` | M6, M7, [S1], [S21] |
| O3 | 4/5 | 8 | Comme O2 | M6, M7, [S1], [S21] |
| O4 | 4/5 | 8 | Comme O2 ; moins de retours d'usage dans le dépôt du golden repo ; la documentation donne un tag `extra` inexistant (hors option notée) | M6, M7, [S1] |

### 5.9 Coût (managé ou opérationnel), poids 5

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O1 | 5/5 | 5 | Image gratuite sur le registre de Microsoft ; montées par l'approbation de l'ADR-016, comme pour les autres | [S6], [S25] |
| O2 | 5/5 | 5 | Idem ; même mécanique de montée | [S6], [S25] |
| O3 | 5/5 | 5 | Idem | [S6], [S25] |
| O4 | 5/5 | 5 | Idem | [S6], [S25] |

## 6. Grille pondérée

| Critère | Poids | O1 | O2 | O3 | O4 |
| --- | --- | --- | --- | --- | --- |
| Critères éliminatoires (section 3) | éliminatoire | passe | passe | passe | passe |
| Licence et liberté d'usage | 15 | 4/5, 12 pts | 5/5, 15 pts | 4/5, 12 pts | 4/5, 12 pts |
| Gouvernance (fondation, multi-vendeurs) | 15 | 3/5, 9 pts | 3/5, 9 pts | 3/5, 9 pts | 2/5, 6 pts |
| Maturité et adoption | 15 | 5/5, 15 pts | 4/5, 12 pts | 4/5, 12 pts | 3/5, 9 pts |
| Activité et maintenance | 10 | 5/5, 10 pts | 4/5, 8 pts | 4/5, 8 pts | 4/5, 8 pts |
| Sécurité (CVE, réactivité) | 10 | 3/5, 6 pts | 4/5, 8 pts | 4/5, 8 pts | 4/5, 8 pts |
| Empreinte sur PC (RAM, CPU, démarrage) | 10 | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts |
| Portabilité multi-cloud | 10 | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts |
| Expérience dev et documentation | 10 | 5/5, 10 pts | 4/5, 8 pts | 4/5, 8 pts | 4/5, 8 pts |
| Coût (managé ou opérationnel) | 5 | 5/5, 5 pts | 5/5, 5 pts | 5/5, 5 pts | 5/5, 5 pts |
| Total | 100 | 87 / 100 | 85 / 100 | 82 / 100 | 76 / 100 |

## 7. Verdict proposé

[BENCH] Option proposée par la grille : O1, `aspnet:10.0.15` Ubuntu, avec 87 points, devant O2 `noble-chiseled` (85) de 2 points. O3 vient à 82 et O4 à 76.

[BENCH] Pourquoi. Le chiseled réduit nettement ce que Trivy voit : de 108 à 19 composants, de 97 à 8 paquets deb, de 40 à 8 résultats (série 2), plus de shell ni de `apt`, une image de 292 à 136 Mo sur le moteur et une base compressée de 104 à 57 Mo. Les quatre images démarrent en 1,6 à 1,8 s sous le profil `restricted` et répondent 200 aux deux sondes avec la base et le cache : la compatibilité ne départage pas. La grille ne paie pas ce gain en empreinte, parce que ses seuils sont absolus (aucune option ne les franchit), ni en coût. Il lui reste la sécurité, où O2 gagne 2 points, et elle lui retire 7 points sur la maturité, l'activité et l'expérience dev, où le statu quo est plus ancien et garde un shell.

[BENCH] Sensibilité. L'écart tient dans un seul cran : si la sécurité d'O2 passait à 5 (un seul cran, justifié par les 0 résultats de la série 1 à la base du 2026-11-30), O2 égale O1 à 87. Si la maturité d'O2 passait à 5, O2 passerait devant à 88. Si la sécurité d'O1 passait à 2, O1 tomberait à 85 et égalerait O2. À l'inverse, O1 à moins de 10 % du seuil 1 : une base compressée de 112,5 Mo ou plus lui retirerait un cran d'empreinte, soit 85 contre 85. Le verdict repose donc sur le barème de sécurité et sur la maturité, deux notes de jugement.

[BENCH] Gouvernance. Aucune option ne sort du principe V : les quatre sont des images d'un éditeur unique, l'image actuelle comprise. Aucune nouvelle dérogation n'est demandée.

[BENCH] Réserves. Mesure faite sur batterie (32 % puis 5 %), sur une machine arm64 ; amd64 n'est lu qu'au registre et par le scan de la base. O3 apporte ICU et tzdata, dont l'API n'a aucun besoin (invariant, aucun fuseau) : son seul effet est de coûter 38 Mo et un résultat de plus. O4 a une version de distribution sans date de fin publiée, et Azure Linux 4 est trop récent. Prochaine vérification : à la montée de .NET 10.0.16, et avant tout ADR, la relecture des condensats dans `dotnet/versions` (7 jours le 2026-12-01 à 19:43 UTC pour O2).

[BENCH] Suites si le DSI retient O2. Un ADR de [ARCHI] qui tranche le barème de sécurité. Changer la ligne `FROM` et son commentaire dans `golden/saas-b2b/src/Api/Dockerfile`, la constante `runtime` de `golden/saas-b2b/policy/image_digests_test.rego` et le relevé RS-18 de `specs/001-golden-repo-saas-b2b/research.md`. Documenter le débogage par `kubectl debug` dans le README du projet généré. Corriger le chiffre de `ROADMAP.md` : le chiseled retire 89 paquets deb sur 97, les 8 autres y restent (M5), pas 97. Entrées `catalog/` à créer ou à dater : l'image d'exécution de l'API, avec licence, gouvernance, statut, date et source (principe IV). Aucun risque nouveau pour `docs/risques.md`, sinon la dépendance aux tranches de Canonical.

## 8. Limites et biais

| Limite | Effet possible sur le verdict | Ce qui la lèverait |
| --- | --- | --- |
| Machine sur batterie : 32 % au début, 5 % à la fin, sans secteur | Temps de démarrage possiblement plus longs que sur secteur, sans effet sur les tailles, les contenus ni les vulnérabilités ; aucune option ne s'approche d'un seuil de temps | Relancer le script sur secteur, avec `ALLOW_BATTERY=0` |
| Série sur kind limitée à O1 à O4, trois exécutions après l'échauffement, sans `cc`, `rc` ni `az4` | Les options de sensibilité n'ont ni démarrage ni mémoire | `OPTIONS="u0 u1 c cx az3 cc rc az4" PHASES="static kind"` |
| Sonde de disponibilité à 1 s : le démarrage est quantifié à environ 1 s, et les écarts de 0,2 à 0,4 s sont du bruit | M1 ne départage pas, ce que la notation reprend | Mesurer par le journal de l'API avec horodatage |
| Mémoire lue par le kubelet, deux paliers (34 à 40 et 54 à 62 Mio) | M2 ne départage pas ; les médianes d'une option ne sont pas fiables à 20 Mio près | Échantillonner plus longtemps, avec des relevés plus serrés |
| Construction et tailles mesurées en arm64, la CI en amd64 | Les tailles amd64 diffèrent : seules les bases compressées sont lues en amd64 | Lire le job `scan-images` de la CI après un essai de changement |
| Base de Trivy datée de la minute, deux séries à 16 heures d'écart | Les chiffres de vulnérabilités bougent (24 à 40 pour O1) ; la notation lit la série 2 | Scanner dans le même run que la notation ; ré-évaluer à l'ADR |
| Azure Linux distroless : Trivy sans licences, et sans prise en charge d'Azure Linux 4 | O4 non vérifié sur les licences ; `az4` à zéro résultat n'a pas de valeur | Un second scanneur (Grype, Docker Scout) |
| Barèmes de sécurité et de maturité écrits après la lecture de la série 1 | La note d'O2 en sécurité peut être trop basse ou trop haute d'un cran | Relecture [SECU], et fixer le barème avant les mesures la prochaine fois |
| Sources tenues par l'éditeur lui-même (Microsoft, Canonical) pour la maturité et le suivi | Les dates de fin de support viennent de l'éditeur | Aucune source indépendante lue |
| Une seule version, 10.0.15 | Le comptage de CVE vaut pour cette reconstruction | Relancer à 10.0.16 |

## 9. Sources

| ID | URL | Lue le | Ce que la source établit | Officielle |
| --- | --- | --- | --- | --- |
| S1 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/distroless.md> | 2026-12-01 | Définition du distroless, ni shell ni gestionnaire de paquets, utilisateur non root, `-extra` avec ICU et tzdata, exemples de tags | Oui |
| S2 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/image-variants.md> | 2026-12-01 | Alpine et chiseled sans ICU ni tzdata par défaut, `extra`, `composite` | Oui |
| S3 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/ubuntu-chiseled.md> | 2026-12-01 | Chiseled : paquets minimaux, tranches Chisel, chiseled remplace l'image Ubuntu complète si aucun script shell | Oui |
| S4 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/azurelinux.md> | 2026-12-01 | Azure Linux « MIT-licensed », tags distroless | Oui |
| S5 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/supported-platforms.md> | 2026-12-01 | Les mises à jour d'images s'arrêtent à la fin de .NET ou quand la base ne reçoit plus de mises à jour | Oui |
| S6 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/README.md> | 2026-12-01 | Politique de mise à jour des images (12 h, mensuelle, CVE critiques), licences | Oui |
| S7 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/SECURITY.md> | 2026-12-01 | Signalement par MSRC | Oui |
| S8 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/image-signatures.md> | 2026-12-01 | Images signées par Notary Project | Oui |
| S9 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/src/runtime-deps/10.0/noble-chiseled/amd64/Dockerfile> | 2026-12-01 | `APP_UID=1654`, port 8080, mode invariant, 8 tranches de paquets, utilisateur `app` | Oui |
| S10 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/src/runtime-deps/10.0/noble/amd64/Dockerfile> | 2026-12-01 | Image Ubuntu complète : `libicu74`, `tzdata`, `APP_UID=1654` | Oui |
| S11 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/src/runtime-deps/10.0/azurelinux3.0-distroless/amd64/Dockerfile> | 2026-12-01 | Azure Linux distroless : base `azurelinux/distroless/minimal:3.0`, `APP_UID=1654` | Oui |
| S12 | <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/src/aspnet/10.0/noble-chiseled/amd64/Dockerfile> | 2026-12-01 | ASP.NET Core 10.0.15 copié dans l'image chiseled | Oui |
| S13 | <https://github.com/dotnet/core/blob/main/release-notes/10.0/releases.json> | 2026-12-01 | 10.0.15 le 2026-11-10, dernière version ; fin de support le 2028-11-14 ; LTS | Oui |
| S14 | <https://github.com/dotnet/versions/commits/main/build-info/docker/image-info.dotnet-dotnet-docker-main.json> | 2026-12-01 | Commits `55dceb8f`, `782fa161`, `482691fd`, `9fbd1449`, `43cfbeff` : entrée de chaque condensat, rythme des reconstructions | Oui |
| S15 | Registre `mcr.microsoft.com/dotnet/aspnet`, lu par `docker buildx imagetools inspect` (index et manifestes), et dossiers `src/aspnet/10.0` de S1 par l'API GitHub | 2026-12-01 | Condensats d'index de chaque tag, existence des tags, plates-formes et volumes compressés | Oui |
| S16 | <https://ubuntu.com/about/release-cycle> | 2026-12-01 | Ubuntu 24.04 : fin de la maintenance de sécurité standard en mai 2029 ; 26.04 en mai 2031 | Oui |
| S17 | <https://learn.microsoft.com/en-us/azure/azure-linux/release-cadence-lifecycle> | 2026-12-01 | Page centrée sur Azure Linux 4, correctifs de sécurité mensuels, aucune date de fin de la version 3.0 | Oui |
| S18 | <https://learn.microsoft.com/en-us/azure/azure-linux/aks-support-cycle> | 2026-12-01 | Azure Linux 3.0 : dernière version d'AKS « roughly three years after 1.32 », sans date | Oui |
| S19 | <https://learn.microsoft.com/en-us/azure/azure-linux/manage-common-vulnerabilities-exposures> | 2026-12-01 | Correctifs mensuels, critiques et élevés possibles avant le mois suivant ; page rédigée pour Azure Linux 4 | Oui |
| S20 | <https://github.com/aquasecurity/trivy/blob/v0.76.2/docs/guide/coverage/os/azure.md> | 2026-12-01 | Azure Linux 1.0, 2.0 et 3.0 pris en charge, distroless sans licences ; version 4 absente | Oui |
| S21 | <https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/> | 2026-12-01 | Conteneurs éphémères, stables depuis Kubernetes 1.25, utiles quand l'image n'a pas d'outils de débogage | Oui |
| S22 | <https://docs.renovatebot.com/modules/versioning/docker/> | 2026-12-01 | Le texte après le premier tiret sert d'indicateur de compatibilité ; le cas `noble-chiseled` n'y est pas cité | Oui |
| S23 | <https://opensource.org/license/mit> | 2026-12-01 | MIT approuvée par l'OSI | Oui |
| S24 | API GitHub : `repos/dotnet/dotnet-docker`, `canonical/chisel`, `canonical/chisel-releases`, `microsoft/azurelinux` (licence, archivage, pushs, commits depuis 2025-12-01, releases) | 2026-12-01 | MIT, AGPL-3.0, AGPL-3.0, MIT ; aucun archivé ; 413, 33, 31 et 2153 commits en douze mois ; Chisel v1.5.1 le 2026-09-29 ; Azure Linux 3.0.20261116 le 2026-11-17 | Oui |
| S25 | `docs/adr/ADR-016-images-sans-date.md` et `.specify/memory/constitution.md` (2.0.0), principes V, VI, VIII | 2026-12-01 | Montée des images de mcr.microsoft.com sur approbation de Lucas ; règle des 7 jours | Oui |
| S26 | API GitHub : premiers commits de `documentation/ubuntu-chiseled.md` (2023-10-31, `extra` le 2024-01-04), `documentation/azurelinux.md` (2024-07-17) et `src/aspnet/10.0/azurelinux4.0-distroless` (2026-11-18) | 2026-12-01 | Ancienneté des variantes | Oui |

## 10. Relectures

| Relecteur | Porte sur | Date | Avis |
| --- | --- | --- | --- |
| [SECU] | Licences, critères éliminatoires, sécurité | à venir | Relue par lot de PR, après la fusion (CLAUDE.md, « Rythme de livraison ») |
| [FINOPS] | Coût | à venir | Aucun coût de licence ni de service : sans objet probable |

[SECU] Remarques et suite donnée : en attente.

[FINOPS] Remarques et suite donnée : en attente.
