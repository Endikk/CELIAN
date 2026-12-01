# Rapport de démo de la gate (étape 17)

Ce rapport est incomplet par construction. Il a deux parties. La première
(« Premier relevé ») date de l'après-midi du 2026-12-01, avant le correctif du
démarrage à froid (#117). La seconde (« Série du soir ») est la série de gate 2
du même jour, relevée par [OPS] avec les scripts de `tests/bench/` sur la
branche `feat/golden-gate2-demo`, correctif compris (protocole :
`demo-protocol.md`). Elle apporte D02 à froid et à chaud pour les deux profils,
D03, D04 et T160. Il manque encore D01 (une personne qui ne connaît pas le
dépôt), D05 (poste coupé du réseau, par Lucas), le débit visé de [FINOPS] et les
scénarios du quickstart rejoués à la main. T154, T156 et T157 restent ouvertes.
Les nombres sont des relevés bruts du 2026-12-01, sauf ceux qui portent la
mention « calcul ».

## Premier relevé (après-midi du 2026-12-01, avant #117)

### Poste et conditions

| | |
| --- | --- |
| Poste | Mac, Darwin 27.2.0, arm64 ; le poste de développement, pas un poste propre au sens strict |
| Moteur | OrbStack (version non relevée), moteur Docker 29.8.2, aarch64, 12 015 Mio déclarés (12 598 894 592 octets), 14 processeurs |
| kind | v0.33.0 |
| Dépôt | `e4c578e` (main) pour les quatre premiers lancements, `072de2b` (même couche locale, plus la variable de démontage de la couche `gcp`) pour les suivants |
| Connexion | interface `en0` ; type et débit annoncé non notés ; le débit n'est pas mesuré à part |
| Profil | `PROFILE=standard` forcé (le moteur déclare 12 015 Mio, 3 584 Mio demandés) |
| Avant l'essai à froid | aucun cluster, aucun conteneur `saas-b2b-mirror`, volume du miroir retiré par `task mirror:purge`, images `saas-b2b.invalid/*` retirées |
| Ce que le poste avait déjà | le cache du moteur : images de base des constructions (`mcr.microsoft.com/dotnet/sdk:10.0`, `node:22-alpine`, entre autres), image du nœud et image de zot (déduit : étape `cluster` en 27 s et `mirror` en 2 s, impossibles avec un tirage ; `pinned.tsv` n'existait pas encore) ; le cache de construction de BuildKit, dont les étapes `images` de 3 à 15 s montrent qu'il a servi |

Le cache de construction et les images de base ne sont pas vidés : ils servent à
d'autres projets du poste. Le premier démarrage mesuré ici est donc un plancher
pour le volume et pour le temps de construction, comme le dit le protocole.

### D02 : premier démarrage du profil standard

Le premier `task up` n'a pas abouti. Il a fallu quatre lancements. Les trois
premiers se sont arrêtés sur la limite de 300 s d'une étape.

| Lancement | Début (UTC) | Durée | Sortie | Étape et message |
| --- | --- | --- | --- | --- |
| 1, à froid | 13:23:49 | 474 s | 201 | `flux` : `the controller source-controller is not available within 300s` |
| 2 | 13:32:18 | 265 s | 201 | `flux` : même message ; `source-controller` « exceeded its progress deadline » |
| 3 | 13:45:37 | 321 s | 201 | `database` : « the database is not ready within 300 s », et la ligne « A container still waits for docker.io/library/postgres:18.7-trixie@sha256:eb63372c... from the registry docker.io, after 300 s » |
| 4 | 14:02:52 | 173 s | 0 | réussi, `Front` et `API` affichés, `ready` attend `/api/healthz` par la gateway |

Entre les lancements, [OPS] a attendu : 35 s, puis 534 s (les pods de Flux
finissaient de tirer leurs images, relevé de `kubectl wait`), puis 713 s (le
pod de Postgres tirait son image). Un lancement immédiat de la personne
n'aurait pas été plus rapide : le lancement 2 est parti 35 s après l'échec du
premier et a échoué de la même façon.

| Durée | Secondes |
| --- | --- |
| Somme des quatre `task up` | 1 233 |
| Attentes entre deux lancements | 1 282 |
| Du premier lancement à la fin du dernier | 2 515 (41 min 55 s) |

Le critère de 900 s de R-04 n'est pas atteint sur ce poste, ce jour, avec cette
connexion : 2 515 s jusqu'au premier succès, dont 173 s pour le lancement qui
réussit. Les durées dépendent du réseau (voir plus bas) et ne se généralisent pas.

Durée par étape, en secondes, des deux lancements qui montrent le plus de
pas (`Step <nom>` de `steps.log`) :

| Étape | Lancement 1 | Lancement 4 | Démarrage à chaud (warm-2) |
| --- | --- | --- | --- |
| preflight | 0 | 0 | 1 |
| cluster | 27 | 0 (cluster existant) | 25 |
| mirror | 2 | 3 | 3 |
| secrets | 1 | 1 | 1 |
| platform | 142 | 5 | 7 |
| flux | arrêtée à 300 s | 1 | 3 |
| images | | 3 | 15 |
| application | | 0 | 0 |
| database | | 0 | 12 |
| identity-database | | 0 | 0 |
| cache | | 5 | 6 |
| identity | | 154 | 17 |
| ready | | 0 | 0 |
| Total affiché | pas de total (échec) | 173 | 91 |

Les étapes du lancement 4 sont courtes parce que les lancements 1 à 3 avaient
déjà créé le cluster et tiré la plate-forme, Flux, Postgres et les images de
l'application. Seul le démarrage `warm-2` repart d'un cluster supprimé.

### Volume

Trois morceaux, séparés comme le protocole le demande.

Volume du miroir, tel que `task up` l'affiche (`Mirror volume`), en MB :

| Moment | Volume |
| --- | --- |
| Fin du lancement 1 | 133,8 |
| Fin du lancement 2 | 157,4 |
| Fin du lancement 3 | 296 |
| Fin du lancement 4 (premier succès) | 769,5 |
| Après le démarrage à chaud `warm-1`, ensuite stable jusqu'à la fin des relevés | 840 |

Le volume complet du profil standard est de 840 MB sur ce poste ce jour-là : un
démarrage à chaud qui ne tire plus rien (`warm-2`) le laisse à 840 MB, et le
journal de zot n'y compte aucune ligne `Copy layer`. Le chiffre de 541,9 MB de
E12-16 date d'avant Keycloak et Mailpit. Celui de 805,4 MB de E15-10 date de
l'étape 15.

Le volume du premier démarrage (769,5 MB) est inférieur au volume complet : voir
le constat E17-2.

Images tirées par le moteur hors du miroir : `before.images` et `after.images`
sont identiques aux lancements 1, 2 et 4, et le lancement 3 y ajoute les quatre
références des deux images construites (`saas-b2b.invalid/api`, 292 MB, et
`saas-b2b.invalid/front`, 13,4 MB, décompressées). L'image du nœud
(`kindest/node:v1.36.4`, 908 755 098 octets lus après coup par `docker image
inspect`) et celle de zot (242 727 422 octets) n'apparaissent pas dans
`docker image ls` sur OrbStack : la différence ne les voit pas. Leur tirage
éventuel n'est donc pas mesuré (`pinned.tsv` corrige cela pour les relevés
suivants).

Octets reçus par `en0`, borne haute (tout programme du poste) :

| Intervalle | Octets reçus | Durée | Débit moyen, borne haute |
| --- | --- | --- | --- |
| Lancement 1 | 361 074 924 | 474 s | 0,76 MB/s, 6,1 Mbit/s |
| Lancement 2 | 90 565 280 | 265 s | 0,34 MB/s, 2,7 Mbit/s |
| Lancement 3 | 112 731 677 | 321 s | 0,35 MB/s, 2,8 Mbit/s |
| Lancement 4 | 658 180 686 | 173 s | 3,80 MB/s, 30,4 Mbit/s |
| Du premier lancement à la fin du dernier, attentes comprises | 1 972 588 061 | 2 515 s | |
| `warm-1` (échec à 300 s sur Flux) | 110 083 654 | 339 s | 0,32 MB/s, 2,6 Mbit/s |

Le total de 1,97 Go dépasse deux fois le volume du miroir. Le relevé ne
permet pas de départager le trafic des autres programmes du poste et des
tirages faits deux fois (constat E17-2).

Ce que ces débits montrent : les lancements 1 à 3 tirent surtout depuis
ghcr.io (Flux) et docker.io (Postgres) à moins de 6 Mbit/s, le lancement 4
tire Keycloak et Mailpit (quay.io, docker.io) à 30 Mbit/s. Un tirage de
`kustomize-controller` (70 494 986 octets d'image, événement du kubelet) a
duré 4 min 59,9 s. Une autre connexion donnerait d'autres nombres.

### Rapport aux 900 s et débit nécessaire (calcul, non mesuré)

Entrées : `T0` = 91 s, le `Total` du démarrage à chaud `warm-2`, qui ne tire
rien ; volume = 840 MB (1 MB pris à 10^6 octets : hypothèse sur l'unité
qu'affiche docker).

- Débit nécessaire : 840 × 8 / (900 − 91) = 8,3 Mbit/s. Avec les 769,5 MB du
  premier succès : 7,6 Mbit/s.
- À 10 Mbit/s, hypothèse de R-04 : 672 s de téléchargement, 763 s avec `T0`.
- Aux débits observés aux lancements 1 à 3 (2,7 à 6,1 Mbit/s, borne haute) : le
  téléchargement de 840 MB prendrait de 1 100 à 2 500 s.

Le débit visé reste à fixer par [FINOPS] après lecture de ces nombres.
10 Mbit/s est une hypothèse, pas une mesure. Le critère des 900 s tient à un
débit utile d'au moins 8,3 Mbit/s pour le volume complet.

### Démarrage à chaud et reprise

| Essai | Condition | Total | Sortie | Volume du miroir après |
| --- | --- | --- | --- | --- |
| `resume-1` | `task up` sur le cluster en marche | 21 s | 0 | 769,5 MB |
| `warm-1` | après `task down`, volume à 769,5 MB | 339 s (durée de bout en bout) | 201 | 840 MB |
| `warm-1-retry` | `task up` sur le cluster de `warm-1` | 55 s | 0 | 840 MB |
| `warm-2` | après `task down`, volume à 840 MB | 91 s | 0 | 840 MB |

`warm-2` est le démarrage à chaud : 91 s, volume inchangé, aucune ligne de
synchronisation au journal de zot, 29 MB reçus par `en0` (autres programmes du
poste). `warm-1` n'en est pas un : le miroir n'avait pas tout (E17-2).

Pour mémoire, la mesure du 2026-11-26 donnait 25 s à chaud pour le profil lite
(README, avant Flux, Keycloak et Mailpit).

### Mémoire du nœud (profil standard complet)

Méthode de BENCH-005 (`docker stats --no-stream` du nœud et du miroir en
continu, puis 120 s de repos), poste et moteur ci-dessus, aucune autre charge
voulue sur le moteur. En Mio.

| Relevé | Pic du nœud | Repos du nœud, moyenne | Repos du nœud, max | Pic du miroir |
| --- | --- | --- | --- | --- |
| Lancement 4 | 2 253,8 | 2 104,1 | 2 169,9 | 78,4 |
| `resume-1` | 2 261,0 | 2 170,3 | 2 257,9 | 85,1 |
| `warm-1-retry` | 2 214,9 | 2 157,0 | 2 214,9 | 81,0 |
| `warm-2` | 2 067,5 | 1 991,9 | 2 067,5 | 93,6 |

Le plus grand relevé est 2 261,0 Mio. Plancher : 2 261,0 × 1,5 = 3 391,5 Mio, soit
3,31 Gio, arrondi au demi-gibioctet supérieur : 3,5 Gio, donc 3 584 Mio. Le seuil
du profil standard (`STANDARD_MIN_MIB`) reste à 3 584 Mio, et le lite à
2 048 Mio (non remesuré). Les trois premiers lancements ont des pics de
1 073,2, 1 153,0 et 1 427,5 Mio parce qu'ils se sont arrêtés avant Keycloak ; ils
ne comptent pas dans le plancher. Le facteur 1,5 reste une hypothèse de
BENCH-005. Aucun essai sur une machine virtuelle de 3,5 Gio : le seuil est un
plancher de contrôle, pas une mesure sur un poste de cette taille.

### Constats

- E17-1 : le message de l'étape `flux` ne nomme ni l'image ni le registre,
  alors que le contrat de `task up` le demande pour un registre lent (« échec
  dans un délai borné, qui nomme le registre »). `flux.sh` attend par
  `kubectl rollout status` et pas par `wait_rollout` (`lib/pull-wait.sh`), que
  l'étape `database` emploie et dont le message nomme `docker.io`.
- E17-2 : `task up` lancé sur un cluster en marche retire et recrée le conteneur
  du miroir (« Mirror: container saas-b2b-mirror removed », lancements 2 à 4),
  ce qui coupe les synchronisations en cours. Après quatre lancements, le volume
  était à 769,5 MB et un démarrage à chaud (`warm-1`) a dû resynchroniser
  `kustomize-controller` depuis ghcr.io (journal de zot : `Copy layer` à
  14:17:18, `successfully synced image` à 14:21:34 ; volume porté à 840 MB) et
  s'est arrêté à 300 s sur Flux. Cause non établie : l'hypothèse est que le nœud
  a tiré cette image directement chez ghcr.io quand le miroir a été coupé, sans
  que zot la termine. Le test E10 ne joue que le premier démarrage sans
  interruption.

### Ce qui restait à faire après le premier relevé

- D01 : une personne qui ne connaît pas le dépôt, trois essais à froid au moins.
- D02 : un essai à froid sur une autre connexion, et sur un moteur sans les
  images du projet, par Lucas et [BENCH].
- D03 : le lite sur un portable de 8 Gio. D04 : à trancher (le poste de mesure
  est arm64 ; voir `demo-protocol.md`).
- D05 : le poste coupé du réseau, construction comprise, par Lucas.
- Le débit visé par [FINOPS], l'écart au budget, et les scénarios 1 à 9 du
  quickstart rejoués (T157).

## Série du soir (2026-12-01, 18:14 à 19:21 UTC, après #117)

Relevés bruts : un dossier par essai, hors du dépôt, dans le scratchpad de la
session d'[OPS] (`.../scratchpad/gate2/<essai>/`). Ils portent le poste, le SHA et
l'interface réseau, donc ils ne se versionnent pas (E17-8) ; les nombres utiles
sont repris ici.

### Poste et conditions de la série

| | |
| --- | --- |
| Poste | Mac arm64, Darwin 27.2.0, 24 Gio de mémoire (`hw.memsize`), le poste de développement de Lucas |
| Moteur | OrbStack 2.2.5, moteur Docker 29.8.2, aarch64, 12 015 Mio déclarés, 14 processeurs ; pour l'essai plafonné, `memory_mib` à 3072, soit 2 979 Mio déclarés |
| kind | v0.33.0 |
| Dépôt | `e269bf0` pour `lite-cold-1`, `52b23bf` pour les essais suivants (mêmes couches locales, seuls les scripts de mesure changent), `678537b` pour le contrôle `lite chaud` du script corrigé, `fd9bde9` pour les trois passages de T160 |
| Connexion | `en0`, une carte Wi-Fi ; débit annoncé non relevé ; le poste n'a pas été isolé du réseau |
| Avant chaque essai à froid | aucun cluster, aucun conteneur du miroir, volume du miroir retiré (`task mirror:purge`), images `saas-b2b.invalid/*` retirées |
| Ce que le poste avait déjà | l'image du nœud (908 755 098 octets) et celle de zot (242 727 422 octets), lues présentes par `pinned.tsv` avant chaque essai ; les images de base des constructions et le cache de BuildKit (les étapes `images` durent de 4 à 10 s) |
| Autres charges | aucune voulue. Le poste n'est pas propre au sens strict du protocole : ni cache du moteur vidé, ni poste isolé. Le volume lu est un plancher, le temps aussi |

Le verrou partagé a été pris pour toute la série et rendu à la fin. Un
premier lancement du pilote à 18:13 a échoué à la seconde (`task` absent du
`PATH` de la session d'arrière-plan) et n'a rien démarré ; ses dossiers ont été
supprimés avant la série retenue.

### D01 : une commande, l'API et le front répondent

Chaque `task up` de la série s'est terminé avec la sortie 0 et la ligne `Ready:
the API and the front answer through the gateway.`, que `task up` n'écrit qu'après
avoir lu un statut 200 sur `/api/healthz` et sur `/` par la gateway (`app.sh`,
fonction `ready`). Cela vaut pour les huit démarrages de la série, et pas pour D01 :
D01 demande une personne qui ne connaît pas le dépôt, et aucun essai n'a été fait
avec elle. D01 reste ouvert.

### D02 : durée par étape, en secondes

Chaque démarrage à froid est un seul `task up`, sans relance.

| Étape | lite froid 1 | lite froid 2 | lite chaud 1 | lite chaud 2 | lite 3 Gio chaud | standard froid 1 | standard froid 2 | standard chaud |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| preflight | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| cluster | 24 | 25 | 24 | 25 | 25 | 26 | 27 | 26 |
| mirror | 4 | 2 | 3 | 3 | 4 | 3 | 3 | 3 |
| secrets | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 2 |
| platform | 37 | 37 | 7 | 7 | 12 | 37 | 37 | 6 |
| flux | | | | | | 400 | 380 | 5 |
| images | 7 | 4 | 4 | 4 | 4 | 6 | 10 | 4 |
| application | 1 | 0 | 0 | 1 | 1 | 0 | 1 | 1 |
| database | 172 | 146 | 8 | 9 | 12 | 142 | 244 | 10 |
| identity-database | | | | | | 0 | 0 | 0 |
| cache | 4 | 4 | 6 | 6 | 4 | 7 | 5 | 7 |
| identity | | | | | | 191 | 230 | 22 |
| ready | 10 | 4 | 0 | 8 | 5 | 0 | 0 | 0 |
| Total affiché | 262 | 225 | 54 | 63 | 68 | 813 | 940 | 88 |

Le critère de 900 s de R-04 : le profil lite le tient largement à froid (225 et
262 s). Le profil standard le tient une fois sur deux : 813 s à froid 1, 940 s à
froid 2, soit 40 s de trop. Les étapes qui attendent le réseau sont toujours les
mêmes : `flux` (ghcr.io, 380 à 400 s), `database` (docker.io, avec Postgres, et
Keycloak en parallèle côté quay.io, 142 à 244 s) et `identity` (quay.io, 191 à
230 s). Sans le correctif de #117, deux de ces étapes auraient dépassé 300 s : ce
sont celles qui s'étaient arrêtées sur la limite lors du premier relevé.

Chaud : lite 54 et 63 s, standard 88 s, avec 26 s de création du cluster dans les
trois cas. L'essai `lite-warm-1` a lu 48,2 Mo sur l'interface et `lite-warm-2` 1,6
Mo : le volume du miroir n'a pas bougé (301,2 MB avant et après), l'écart vient
probablement du trafic d'autres programmes.

### Volume de la série

Trois lectures, séparées comme le protocole le demande.

Volume du miroir (`Mirror volume`, puis `mirror_volume` de `summary.tsv`, relu
120 s après `task up`) :

| Essai | Volume en fin de `task up` | Volume 120 s plus tard |
| --- | --- | --- |
| lite froid 1 | 301,2 MB | 301,2 MB |
| lite froid 2 | 201,7 MB | 301,2 MB |
| standard froid 1 | 820 MB | 820 MB |
| standard froid 2 | 820 MB | 820 MB |

Le volume complet du profil lite est de 301,2 MB, celui du standard de 820 MB
(le premier relevé donnait 840 MB : la lecture de `docker system df` varie d'un
essai à l'autre, ou une image a changé, non établi). `lite froid 2` montre que
zot continue de synchroniser après le « prêt » : constat E17-14.

Octets reçus par les conteneurs (`docker stats`, colonne `NET I/O`). Relevé
seulement pour `standard froid 2` (échantillonneur lancé à côté, toutes les 8 s)
et pour un essai de contrôle `lite chaud` (script corrigé, `netio.tsv`) :

| Essai | Reçu par le miroir (amont) | Reçu par le nœud (miroir) |
| --- | --- | --- |
| standard froid 2, en fin de relevé | 841 MB | 821 MB |
| lite chaud (contrôle du script) | 197 kB | 300 MB |

Le miroir de `standard froid 2` a reçu 841 MB pour un volume de 820 MB : zot ne
télécharge pas deux fois les couches. À chaud, le miroir ne reçoit rien (197 kB)
et le nœud tire 300 MB, de l'intérieur du poste.

Octets reçus par l'interface `en0` pendant `task up`, avec tous les programmes du
poste, donc une borne haute :

| Essai | Octets reçus | Durée | Moyenne | Pointe sur 5 s | Repos de 120 s |
| --- | --- | --- | --- | --- | --- |
| lite froid 1 | 654 MB | 262 s | 20,0 Mbit/s | 32,3 Mbit/s | 0,55 MB/s |
| lite froid 2 | 706 MB | 225 s | 25,1 Mbit/s | 34,4 Mbit/s | 2,00 MB/s |
| standard froid 1 | 2 556 MB | 814 s | 25,1 Mbit/s | 57,4 Mbit/s | 0,41 MB/s |
| standard froid 2 | 2 161 MB | 940 s | 18,4 Mbit/s | 50,5 Mbit/s | 0,05 MB/s |
| lite chaud 2 | 1,6 MB | 63 s | 0,2 Mbit/s | 0,5 Mbit/s | 1,48 MB/s |
| standard chaud | 2,0 MB | 88 s | 0,2 Mbit/s | 0,8 Mbit/s | 1,21 MB/s |

L'interface compte 2,6 fois le volume du miroir au standard (2 161 MB contre
841 MB), et jusqu'à 2 MB/s pendant des repos où rien n'est tiré. Elle ne sert pas
à mesurer le volume : le volume tiré est celui du miroir. Les colonnes « Moyenne »
et « Pointe » ne sont pas un débit de tirage (constat E17-13).

Images tirées par le moteur hors du miroir : `pinned.tsv` donne le même octet
avant et après pour l'image du nœud et celle de zot dans les huit essais, donc
aucun tirage de ces deux images. La liste des images du moteur est la même avant
et après, hors les quatre références construites (`new_images` vaut 4 à froid et 0
à chaud) : aucune image de base n'a été tirée.

### Débit pendant le tirage

Reçu par le miroir de `standard froid 2`, par fenêtres d'environ 3 minutes
(relevés du conteneur, pas de l'interface) :

| Fenêtre | Reçu | Débit |
| --- | --- | --- |
| 38 à 219 s | 189 MB | 8,3 Mbit/s |
| 219 à 400 s | 103 MB | 4,6 Mbit/s |
| 400 à 588 s | 207 MB | 8,8 Mbit/s |
| 588 à 776 s | 228 MB | 9,7 Mbit/s |
| 776 à 956 s | 113 MB | 5,0 Mbit/s |

Le miroir a tiré à 4,6 à 9,7 Mbit/s, alors que l'interface a montré des pointes
de 50 Mbit/s sur 5 s (borne haute, tous programmes). Le journal de zot montre un
tirage image par image : chacune est synchronisée deux fois de suite, la
référence de l'index puis celle du manifeste de la plate-forme, à une à trois
minutes d'écart pour les images de Flux, de Postgres et de Keycloak. Le temps du
démarrage à froid suit donc cette suite de synchronisations, pas seulement le
débit de la ligne (constat E17-13).

### Rapport aux 900 s et débit nécessaire de la série (calcul, non mesuré)

Entrées : `T0` = 88 s pour le standard (démarrage à chaud), 54 s pour le lite
(`lite chaud 1`, le plus court des deux) ; volumes de 820 MB et 301,2 MB ; 1 MB
pris à 10^6 octets (hypothèse sur l'unité qu'affiche docker).

| Profil | Débit nécessaire | Téléchargement à 10 Mbit/s | Avec `T0` |
| --- | --- | --- | --- |
| standard | 820 × 8 / (900 − 88) = 8,1 Mbit/s | 656 s | 744 s |
| lite | 301,2 × 8 / (900 − 54) = 2,8 Mbit/s | 241 s | 295 s |

Mesuré, pas calculé : `standard froid 1` a duré 813 s pour 820 MB, soit une
moyenne de 8,1 Mbit/s sur toute la durée de `task up`, et `standard froid 2` 940 s
pour 841 MB reçus, 7,2 Mbit/s. Les deux sont voisins du débit nécessaire, et c'est
cohérent avec un temps qui frôle les 900 s. Le débit visé reste à fixer par
[FINOPS] : ces nombres décrivent le débit utile de la chaîne zot sur cette
connexion, que rien ne prouve proportionnel à celui de la ligne.

### Mémoire (D03)

Méthode de BENCH-005 : `docker stats --no-stream` du nœud et du miroir en continu
pendant `task up`, puis 120 s de repos. En Mio.

| Essai | Profil | Pic du nœud | Repos du nœud, moyenne | Repos du nœud, max | Pic du miroir |
| --- | --- | --- | --- | --- | --- |
| lite froid 1 | lite | 1 231,9 | 1 202,3 | 1 231,9 | 91,8 |
| lite chaud 1 | lite | 1 123,3 | 1 099,2 | 1 123,3 | 82,6 |
| lite froid 2 | lite | 1 233,9 | 1 158,7 | 1 233,9 | 95,0 |
| lite chaud 2 | lite | 1 197,1 | 1 124,0 | 1 197,1 | 84,7 |
| lite, moteur à 2 979 Mio | lite, choisi par le contrôle préalable | 1 206,3 | 1 140,4 | 1 206,3 | 75,0 |
| standard froid 1 | standard | 2 139,1 | 2 058,3 | 2 136,1 | 91,3 |
| standard chaud | standard | 2 035,7 | 1 971,1 | 2 035,7 | 84,0 |
| standard froid 2 | standard | 2 151,4 | 2 071,4 | 2 138,1 | 99,6 |

Plancher du lite : 1 233,9 × 1,5 = 1 850,9 Mio, soit 1,81 Gio, arrondi au
demi-gibioctet supérieur : 2,0 Gio, donc 2 048 Mio. Le seuil `LITE_MIN_MIB` de
2 048 Mio est confirmé, le facteur 1,5 restant une hypothèse de BENCH-005. Le
standard est à 2 151,4 Mio au plus dans cette série, sous les 2 261,0 Mio du
premier relevé : le seuil de 3 584 Mio ne bouge pas.

Face à un portable de 8 Gio : le nœud et le miroir du lite prennent au plus
1 233,9 + 95,0 = 1 328,9 Mio, soit 1,30 Gio (16 % de 8 192 Mio), en additionnant
deux pics qui ne coïncident pas forcément. Pour voir le profil retenu quand le
moteur est petit, `memory_mib` d'OrbStack a été mis à 3072 le temps d'un essai :
le moteur a déclaré 2 979 Mio, le contrôle préalable a retenu le lite de lui-même
(« the engine declares 2979 MiB, 2048 MiB needed; the standard profile needs 3584
MiB »), et `task up` a abouti en 68 s avec la ligne `Ready:`. Le nœud a pris au
pic 1 206,3 Mio, soit 40 % de la mémoire déclarée. Le réglage d'OrbStack a été
remis à 12288 Mio ensuite (le moteur redéclare 12 598 894 592 octets).

Ce que cette mesure ne montre pas, et ce qui reste ouvert : aucun essai sur un
vrai portable de 8 Gio, donc ni la mémoire que son moteur déclare par défaut, ni
ce que le système et les autres programmes lui laissent ; la mémoire de
BuildKit et du démon pendant une construction à froid est hors des deux conteneurs
mesurés (les constructions de l'essai venaient du cache, 4 à 10 s) ; les
redémarrages des pods pendant l'essai à 2 979 Mio n'ont pas été relevés.
Le chiffre de 3 072 Mio est un point arbitraire de la fenêtre où le lite est
retenu (2 048 à 3 583 Mio), pas la valeur d'un poste réel.

### D04 : le même parcours sur arm64

Tout ce qui précède est un relevé arm64 (`Darwin 27.2.0 arm64`, moteur
`aarch64`) : démarrage à froid et à chaud des deux profils, une commande, `Ready:`
à chaque fois. D04 est relevé ici. Aucun relevé amd64 sur un poste : l'amd64 est
couvert par la CI seulement (E17-19).

### T160 : redémarrage du nœud avec les données de Postgres

Série d'[OPS], `tests/bench/demo-node-restart.sh`, sur un cluster standard créé
par `task up` (volume du miroir gardé). Le script écrit une ligne dans la table
`demo_node_restart` de la base `app` (utilisateur de `db-auth`, mot de passe lu dans
le pod), arrête le conteneur du nœud (`docker stop`), le redémarre (`docker start`),
attend que le conteneur de Postgres ait redémarré et soit prêt, relance `task up`
(le geste de la personne), puis relit les lignes. La série BENCH-011 de
`NODE_RESTART=1` a déjà tourné le 2026-11-24 (ADR-012) sur un cluster d'essai ; elle
n'a pas été rejouée, et celle-ci mesure le cluster du golden repo.

| Passage | `docker stop` | Postgres redémarré et prêt, depuis le début de l'arrêt | `task up` ensuite | Pod | Volume | Lignes gardées |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 10 s | 19 s | 56 s, sortie 0, `Ready:` | même UID | même PVC | 1 sur 1 |
| 2 | 10 s | 20 s | 54 s, sortie 0, `Ready:` | même UID | même PVC | 2 sur 2 |
| 3 | 11 s | 18 s | 83 s, sortie 0, `Ready:` | même UID | même PVC | 3 sur 3 |

À chaque passage, le conteneur de Postgres a redémarré une fois de plus
(compteur de 0 à 3 en trois passages) et les lignes écrites avant l'arrêt sont
là après. Le serveur d'API de Kubernetes répond 16 s après le début de l'arrêt, qui dure 10
à 11 s : c'est le délai de grâce de 10 s de Docker, après lequel le nœud est tué.
Postgres a donc probablement subi une coupure sans arrêt propre (journal de Postgres non lu). Une première série
(`node-restart`, 19:12 UTC) a compté la condition `Ready` du pod, encore vraie
juste après le redémarrage, comme « prêt à 16 s » : ce relevé est invalide, le
script compte maintenant la hausse du compteur de redémarrages, et seules les trois
séries du tableau valent. Cette durée n'est pas celle de BENCH-011 (59,5 s de
médiane, prêt à répondre à `SELECT 1` sur un cluster d'essai). Les deux mesures
diffèrent, on ne les compare pas.

Ce qui n'est pas couvert : un redémarrage du poste ou d'OrbStack (le moteur est
arrêté puis relancé, pas un seul conteneur), une mise en veille, le profil lite
(non rejoué), et un nœud arrêté proprement (`docker stop -t` plus long).

### Constats de la série

Ils sont repris dans `tasks.md` sous E17-12 à E17-19.

- E17-12 : au standard, le premier démarrage prend 813 s et 940 s sur deux essais :
  le critère de 900 s tient une fois sur deux sur cette connexion, et le temps est
  porté par trois étapes (`flux`, `database`, `identity`), toutes en attente d'un
  tirage.
- E17-13 : l'interface réseau du poste n'est pas une mesure de volume (2,6 fois
  celui du miroir, 2 MB/s au repos), et le miroir tire à 4,6 à 9,7 Mbit/s avec des
  pointes de ligne à 50 Mbit/s : la durée dépend de la suite des synchronisations de
  zot, pas seulement de la ligne.
- E17-14 : `lite froid 2` finit `task up` avec 201,7 MB dans le miroir, et 301,2 MB
  deux minutes après. Le « prêt » arrive avant que le miroir soit complet.
- E17-15 : D03 sans portable de 8 Gio, voir plus haut.
- E17-16 : premier relevé de T160 invalide, corrigé.
- E17-17 : D05, ce que le script demande et suppose.
- E17-18 : D01 sans personne, T154 et T157 ouvertes.
- E17-19 : amd64 sans relevé sur un poste.

### D05 : ce que Lucas lance lui-même

Aucun relevé : le poste ne peut pas être coupé du réseau pendant que des agents
tournent, et cette session en est un. Le script et la marche à suivre sont prêts
(`tests/bench/demo-offline.sh`, section « D05 » de `demo-protocol.md`). Les
lignes de D05 de ce rapport restent vides :

| Profil | T1 (`task up` hors réseau, cluster gardé) | T2 (`task down`, puis `task up` hors réseau) |
| --- | --- | --- |
| standard | | |
| lite | | |

### Scénarios 1 à 9 du quickstart

Non rejoués à la main sur ce poste. Les parcours qu'ils décrivent sont ceux des
tests E01 à E31 et S01 à S35 que la CI joue sur kind ; rejouer les neuf à la main
est du travail pour la personne de D01.

### Ce qui reste à Lucas

1. D05, poste coupé du réseau : suivre la marche à suivre de `demo-protocol.md`,
   puis rendre le dossier de relevés.
2. D01 : une personne qui ne connaît pas le dépôt lance la commande ; au moins
   trois essais à froid (la série ci-dessus en compte deux par profil, faits par
   [OPS]).
3. Le débit visé : [FINOPS] le fixe après lecture de ce rapport (il dépend
   de la chaîne zot, pas de la ligne seule).
4. Un essai sur un vrai portable de 8 Gio, s'il en a un, pour lever E17-15.
5. Un essai à froid sur un moteur sans les images du projet ni le cache de
   construction, pour le pire cas du volume et du temps.
6. Un essai sur une autre connexion que le Wi-Fi de ce poste.
