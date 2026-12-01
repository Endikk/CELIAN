# Rapport de démo de la gate (étape 17)

Ce rapport est incomplet par construction. Il contient le premier relevé,
fait par [OPS] le 2026-12-01 sur le poste de mesure avec
`tests/bench/demo-standard.sh` (protocole : `demo-protocol.md`). Il ne contient
ni D01 (une personne qui ne connaît pas le dépôt), ni D03 (portable de 8 Gio),
ni D05 (poste coupé du réseau), ni le débit visé de [FINOPS], ni les scénarios
du quickstart rejoués. T154 à T157 restent ouvertes. Les nombres ci-dessous sont
des relevés bruts du 2026-12-01, sauf ceux qui portent la mention « calcul ».

## Poste et conditions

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

## D02 : premier démarrage du profil standard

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

## Volume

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

## Rapport aux 900 s et débit nécessaire (calcul, non mesuré)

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

## Démarrage à chaud et reprise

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

## Mémoire du nœud (profil standard complet)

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

## Constats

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

## Ce qui reste à faire

- D01 : une personne qui ne connaît pas le dépôt, trois essais à froid au moins.
- D02 : un essai à froid sur une autre connexion, et sur un moteur sans les
  images du projet, par Lucas et [BENCH].
- D03 : le lite sur un portable de 8 Gio. D04 : à trancher (le poste de mesure
  est arm64 ; voir `demo-protocol.md`).
- D05 : le poste coupé du réseau, construction comprise, par Lucas.
- Le débit visé par [FINOPS], l'écart au budget, et les scénarios 1 à 9 du
  quickstart rejoués (T157).
