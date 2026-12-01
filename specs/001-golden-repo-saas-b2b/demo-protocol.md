# Protocole de démo de la gate (étape 17, T153)

Rédigé par [OPS] le 2026-12-01, d'après RS-19 de `research.md` et la méthode de
BENCH-005 (seuils des profils). [BENCH] relit : T153 nomme [DEV] et [BENCH] comme
porteurs, et [OPS] n'a fait que fixer la méthode pour pouvoir mesurer.

Ce protocole dit comment se mesurent D01 à D05 (`plan.md`, « Contrôles de
démo »). Les relevés bruts vont dans `demo-report.md`, une section par essai.
Ce qui n'a pas été mesuré y est écrit comme tel.

## Ce que la démo prouve, et ce qu'elle ne prouve pas

Elle prouve qu'une personne qui ne connaît pas le dépôt obtient, avec une seule
commande, une API et un front qui répondent (D01), et elle chiffre le premier
démarrage du profil standard : durée par étape et volume (D02). Elle rapporte
ces deux nombres au budget de 900 s de R-04, et au débit qu'il exige.

Elle ne fixe pas le débit visé : [FINOPS] le fixe après D02 (`plan.md`, tableau
des décisions ouvertes). Elle ne mesure pas non plus le réseau d'un poste : le
débit effectif se déduit du volume tiré et de la durée de l'étape qui le tire,
il n'a pas son propre test.

## Poste propre

Un essai à froid part d'un poste qui n'a, pour le projet :

- aucun cluster `saas-b2b` (`kind get clusters`) ;
- aucun conteneur `saas-b2b-mirror` ;
- aucun volume `saas-b2b-mirror` (`docker volume ls`) ;
- aucune image `saas-b2b.invalid/*` dans le moteur.

Le cache du moteur n'est pas vidé : il appartient à d'autres projets de la
personne. Le rapport note donc, pour chaque essai, ce qui y était déjà
(`before.images`, voir plus bas) : une image du nœud, de zot ou d'une base de
construction déjà là n'est pas tirée, et le volume du premier démarrage s'en
trouve réduit. Un essai sur un moteur sans aucune image du projet est le seul à
mesurer le pire cas ; sans lui, le volume lu est un plancher.

Le rapport note aussi : le poste (architecture, système), le moteur et sa
version, la mémoire et les processeurs que le moteur déclare, la version de
kind, le SHA du dépôt, la connexion (type : câble, Wi-Fi, mobile ; débit annoncé
par le fournisseur ou par le poste, sans l'avoir mesuré), et ce que le poste
faisait d'autre sur le réseau.

## La personne

D01 demande une personne qui ne connaît pas le dépôt, avec une seule commande.
Elle reçoit l'adresse du dépôt et le README, rien d'autre. Celle ou celui qui
observe ne répond à aucune question sur le fonctionnement : il note ce qui a été
demandé, ce qui a bloqué, et le temps entre la première commande et la première
réponse de l'API et du front.

Un essai où l'observateur a aidé compte, mais le rapport le dit et ne le range
pas sous D01.

## Mesures d'un démarrage

Le script `tests/bench/demo-standard.sh` fait toutes les mesures d'un
démarrage et écrit les relevés bruts dans un dossier neuf, hors du dépôt (E17-8 :
`steps.log` et `meta.tsv` portent le poste, le SHA et l'interface réseau, et ne
se versionnent pas). `DEMO_PROFILE` choisit le profil forcé, `standard` par
défaut ; `auto` ne force rien et laisse le contrôle préalable choisir selon la
mémoire que le moteur déclare (D03) :

```text
[DEMO_PROFILE=standard|lite|auto] tests/bench/demo-standard.sh cold|warm|resume DOSSIER
```

- `cold` : premier démarrage, poste propre au sens ci-dessus ;
- `warm` : après `task down`, le volume du miroir gardé ; c'est le démarrage
  à chaud, celui qui ne tire plus rien sur le réseau ;
- `resume` : `task up` sur le cluster déjà en marche.

Chaque essai produit :

| Fichier | Contenu |
| --- | --- |
| `meta.tsv` | poste, moteur, mémoire déclarée, kind, SHA, dates, code de sortie de `task up` |
| `steps.log` | la sortie de `task up`, avec `Step <nom>: <n> s.` et `Total: <n> s.` |
| `before.images`, `after.images` | les images du moteur avant et après (identifiant, nom, taille) |
| `pinned.tsv` | l'image du nœud et celle de zot, nommées par condensat, que `docker image ls` ne liste pas sur OrbStack : octets, ou `absent`, lus par `docker image inspect` avant et après |
| `memory.tsv` | un échantillon de `docker stats --no-stream` du nœud et du miroir, en continu pendant `task up` puis pendant 120 s de repos |
| `net.tsv` | octets reçus par l'interface de la route par défaut, avant, après `task up`, après le repos |
| `net-samples.tsv` | le même compteur toutes les 5 s, pour le débit pendant le tirage (borne haute, comme `net.tsv`) |
| `summary.tsv` | durée, pic et repos du nœud et du miroir, volume du miroir, nombre d'images nouvelles, profil retenu et ligne `Ready:` de `task up` |

### Durée

La durée de D02 est le `Total` de `task up`, lue à la seconde, et le détail est
dans les lignes `Step`. Le script mesure aussi la durée de `task up` de bout
en bout, pour vérifier que les deux s'accordent.

Un `task up` qui échoue est un résultat, pas un essai à jeter : le rapport donne
son code de sortie, l'étape où il s'est arrêté et le message. Le premier
démarrage ne finit qu'au premier `task up` qui sort à zéro. Le temps pour y
arriver s'écrit alors en trois nombres : la somme des durées de chaque `task up`,
le temps passé entre deux lancements (attente ou geste de la personne), et le
temps écoulé du premier lancement à la fin du dernier. Le critère des 900 s se
lit sur ce dernier nombre ; le `Total` du `task up` réussi n'en est que la fin.

### Volume

Le volume d'un premier démarrage se lit en trois morceaux, parce qu'aucun ne
suffit seul :

1. le volume du miroir (`Mirror volume <nom>: <taille>.` à la fin de `task up`,
   et `mirror_volume` de `summary.tsv`) : les images que zot a tirées de ghcr.io,
   quay.io et docker.io, telles que zot les stocke. C'est le seul morceau
   mesuré en octets de dépôt ;
2. les images que le moteur a tirées lui-même, hors du miroir : l'image du
   nœud, celle de zot, les bases des constructions. Elles se lisent par
   différence entre `before.images` et `after.images`, et `pinned.tsv` pour les
   deux images à condensat, en taille décompressée (la taille que le moteur
   affiche, pas l'octet transféré) ;
3. les octets reçus par l'interface (`net.tsv`) : une borne haute, parce qu'ils
   comptent tout programme du poste, pendant l'essai.

Le rapport donne les trois séparément, et écrit « volume tiré » seulement pour
le premier. Un nombre qui additionnerait une taille compressée et une taille
décompressée n'est pas écrit.

### Rapport aux 900 s et au débit

Le calcul est écrit dans le rapport avec ses deux entrées, et il est marqué
« calcul, non mesuré » :

- `T0` : le `Total` du démarrage à chaud, qui ne tire rien sur le réseau, est
  pris comme durée sans téléchargement ;
- débit nécessaire = volume du miroir × 8 / (900 − T0), en Mbit/s ;
- durée de téléchargement à un débit donné = volume du miroir × 8 / débit.

Le débit visé n'est pas écrit ici : [FINOPS] le fixe après D02 et le rapport le
reprend. 10 Mbit/s est une hypothèse de R-04, pas une mesure.

### Mémoire du nœud

Méthode de BENCH-005, appliquée au profil complet : un échantillon de
`docker stats --no-stream` du conteneur du nœud et de celui du miroir en
continu pendant `task up`, puis 120 s de repos sans autre charge sur le moteur.
Le pic et le repos se lisent dans `summary.tsv`. Le plancher d'un profil est le
plus grand du repos et du pic, multiplié par 1,5 et arrondi au demi-gibioctet
supérieur ; le facteur 1,5 reste une hypothèse de BENCH-005.

### D03 sur un moteur plafonné

Faute d'un portable de 8 Gio, D03 se joue sur un moteur dont on baisse la mémoire
déclarée : avec OrbStack, `orb config set memory_mib <n>`, puis `orb stop` et
`orb start` (le réglage ne s'applique qu'après), `DEMO_PROFILE=auto
tests/bench/demo-standard.sh warm DOSSIER`, et le réglage d'origine remis de la
même façon. Le contrôle préalable choisit le profil de lui-même : le lite entre
2 048 et 3 583 Mio, le standard au-delà. Le nombre choisi est un point de cette
fenêtre, pas la mémoire d'un poste réel, et la mémoire de BuildKit pendant une
construction à froid n'est pas dans les deux conteneurs mesurés.

## Redémarrage du nœud (T160)

`tests/bench/demo-node-restart.sh DOSSIER`, sur un cluster que `task up` a créé :
écrit une ligne dans la base `app`, arrête puis redémarre le conteneur du nœud
(`docker stop`, `docker start`, ce conteneur seul, après contrôle de son
étiquette kind), compte les secondes jusqu'à ce que le conteneur de Postgres ait
redémarré et soit prêt, relance `task up`, relit les lignes. Le compteur de
redémarrages sert de repère parce que la condition `Ready` du pod reste vraie
après le redémarrage du nœud, avant que le kubelet l'ait vu. `docker stop` laisse
10 s au nœud avant de le tuer.

## Les cinq contrôles

| Contrôle | Comment | Qui | État |
| --- | --- | --- | --- |
| D01 | une personne, une commande, API et front qui répondent, à chaque essai ; au moins trois essais à froid | Lucas, [BENCH] | `Ready:` relevé à chaque démarrage de la série d'[OPS], mais aucune personne qui ne connaît pas le dépôt : à faire |
| D02 | `cold` sur poste propre, rapporté aux 900 s et au débit nécessaire | Lucas, [BENCH] | relevé par [OPS] le 2026-12-01 : deux essais à froid par profil (`demo-report.md`) ; poste de développement, pas un poste propre |
| D03 | profil lite sur un portable de 8 Gio : le moteur y déclare la mémoire que le poste lui donne ; relever ce qu'il déclare, le profil que `task up` retient, le pic et le repos du nœud | [BENCH], [FINOPS] | relevé par [OPS] sur un moteur plafonné à 3 072 Mio (`DEMO_PROFILE=auto`) ; aucun portable de 8 Gio réel |
| D04 | même parcours sur un poste arm64 ; le poste de mesure d'[OPS] l'est : les relevés de D02 et D03 sont des relevés arm64 | [BENCH], [FINOPS] | relevé le 2026-12-01 ; l'amd64 n'est couvert que par la CI |
| D05 | T1 et T2 de l'ADR-011 sur un poste réellement coupé du réseau, construction comprise ; script `tests/bench/demo-offline.sh` et marche à suivre ci-dessous | Lucas | prêt, à lancer par Lucas |

## D05 : marche à suivre pour Lucas

D05 ne peut pas se jouer pendant qu'un agent travaille : il faut couper le
poste entier du réseau, et une session d'agent a besoin du réseau. Lucas le
lance lui-même, depuis un terminal, session fermée, puis rend le dossier de
relevés au DSI.

Ce que ça demande :

- un poste qui a déjà fait un premier démarrage avec le réseau, le moteur en
  marche, `task`, `kind`, `kubectl`, `docker` et `nc` sur le `PATH` ;
- le dépôt au SHA à mesurer, sans modification locale (le script note `git_dirty`) ;
- de la place disque pour le volume du miroir (820 MB) et le cache de construction ;
- de la durée : la préparation tire 820 MB si le miroir est vide (de 13 à 16 min
  sur ce poste, voir `demo-report.md`), le passage hors réseau lance cinq
  `task up`, tous à chaud, soit de l'ordre de 10
  minutes d'après les durées à chaud (calcul, non mesuré) ;
- une coupure complète : Wi-Fi, Ethernet et VPN éteints, pas de partage de
  connexion d'un téléphone. Le script refuse de démarrer si l'un des hôtes
  suivants répond sur le port 443 : `registry-1.docker.io`, `auth.docker.io`,
  `index.docker.io`, `ghcr.io`, `quay.io`, `mcr.microsoft.com`,
  `registry.npmjs.org`, `api.nuget.org`, `dl-cdn.alpinelinux.org`. Les trois
  derniers sont ceux de la construction (npm, NuGet, apk).

Les commandes, dans l'ordre, depuis la racine du dépôt :

```text
tests/bench/demo-offline.sh prepare ~/demo-d05-prepare     # avec le réseau
# lire builds.tsv et bases.tsv : toute base « present », chaque construction
# avec autant d'étapes « cached » que d'étapes
# couper le réseau (Wi-Fi, Ethernet, VPN)
tests/bench/demo-offline.sh check                          # chaque hôte doit afficher « cut »
tests/bench/demo-offline.sh run ~/demo-d05-run
# rétablir le réseau, puis remettre les deux dossiers au DSI
```

Ce que fait `prepare` : un `task up` standard avec le réseau (le miroir se remplit,
les images de l'API et du front se construisent), puis la lecture de chaque image de
base des deux Dockerfiles (condensat) dans le moteur, puis une seconde construction
de chaque image, avec les messages de BuildKit, pour compter les étapes en cache. Il
laisse le cluster standard en marche, et refuse de commencer s'il en existe déjà un.

Ce que fait `run`, après avoir vérifié la coupure :

1. standard T1 : `task up` sur le cluster que `prepare` a laissé ;
2. standard T2 : `task down` (le volume du miroir reste), puis `task up` crée un
   cluster neuf ;
3. lite : `task down`, `task up` (cluster neuf, premier démarrage hors réseau),
   `task up` encore (T1), `task down` puis `task up` (T2) ;
4. `task down` final, puis un second contrôle de la coupure.

Chaque étape écrit `steps.log` et la sortie ; `results.tsv` donne par ligne le
profil, l'étape, la sortie, les secondes et la ligne `Ready:`. Une étape qui
échoue n'arrête pas les suivantes : le dossier dit laquelle a échoué.

La construction hors réseau est le point fragile. `docker build` ne tire rien
sans `--pull`, mais chaque étape qui a besoin du réseau doit se retrouver en cache de
couches : `apk add --upgrade 'libssl3>=3.5.9-r2' 'libcrypto3>=3.5.9-r2'` dans
l'étage final du front (E18-19), `npm ci` et `dotnet restore` dans les étages qui
précèdent. Une étape en cache n'ouvre pas de connexion ; une étape hors cache
échoue sans réseau, avec l'erreur d'`apk`, de npm ou de NuGet. Le cache disparaît
après `docker builder prune` ou `docker system prune`, ou si un fichier d'une étape
change : dans ces cas, T2 échoue sur `images`, et cet échec dit que le cache manquait, pas que le miroir est
en défaut. Si `builds.tsv` montre moins d'étapes en cache que d'étapes, il faut
relancer `prepare` d'abord. Que BuildKit résolve les bases par condensat sans le
réseau quand elles sont dans le moteur, aucun essai ne l'a établi : D05 est le
premier.

Ce que D05 ne couvre pas : le profil standard hors réseau n'a pas d'autre essai
sur poste (la CI joue E10 en lite, et #114 l'étend au standard) ; la coupure du
script ne vérifie que ces neuf hôtes, un hôte oublié par le script serait vu
joignable par la construction sans que le script le sache.

## Ce que le protocole laisse ouvert

- Le débit effectif du poste n'est pas mesuré à part. Si [FINOPS] veut un débit
  mesuré, il faut un essai de téléchargement d'un fichier de taille connue, que
  les règles du dépôt interdisent aux agents (`curl`, `wget`) : il se fait à la
  main, par Lucas.
- Un volume de miroir à froid dépend de l'ordre dans lequel zot reçoit les
  demandes ; deux essais à froid donnent des volumes proches, pas égaux. Le
  rapport donne chaque essai, sans moyenne tant qu'il n'y en a pas trois.
- Les images dont la taille compressée n'est pas lue ne sont pas additionnées
  au volume du miroir.
