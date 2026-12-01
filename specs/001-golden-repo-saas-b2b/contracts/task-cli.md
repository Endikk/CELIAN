# Contrat : commandes du Taskfile

Seul `task up` a un nom fixé (principe VII). Les autres noms sont provisoires, comme dans les ADR-006 et ADR-011 : le PRD renvoie à la phase 5 les noms des commandes autres que `task up`. La syntaxe interne de Task est à vérifier (research RS-09) ; ce contrat ne décrit que ce que voit l'utilisateur.

Règles communes à toutes les commandes :

- chaque commande vise le kubeconfig du projet et le contexte du cluster local, jamais le kubeconfig par défaut de l'utilisateur (FR-019) ;
- une tâche qui manipule un secret n'affiche ni ses commandes ni ses valeurs ;
- une erreur s'affiche en une phrase qui dit ce qui manque et quoi faire, et la commande sort avec un code non nul ;
- rien ne contacte un cluster cloud ni un service payant.

## `task up`

Démarre ou reprend l'environnement local.

Entrée facultative : `PROFILE=lite` ou `PROFILE=standard`, qui force le profil.

Préconditions vérifiées avant toute création, dans cet ordre :

| Contrôle | Échec |
| --- | --- |
| Moteur de conteneurs joignable | message qui nomme le moteur attendu ; rien de créé |
| Version exacte de kind, mineure de kubectl dans la plage, Docker Engine 28.0.0 au moins sous Linux | message avec la version trouvée, la version attendue et le renvoi au README |
| Mémoire déclarée par le moteur | profil choisi et annoncé ; sous le lite, refus avec la mémoire qui manque |
| Ports de l'hôte libres en 127.0.0.1 | arrêt qui nomme le port pris ; rien de créé |
| Configuration du miroir présente | refus de lancer le miroir |

Effets, dans l'ordre du [plan](../plan.md) (section « Ce que fait `task up` ») : cluster, miroir, plate-forme, images, namespace et Secrets, application, attente de « prêt ».

Sortie en cas de succès :

- le profil retenu ;
- l'adresse du front et celle de l'API, en `http://localhost:<port>/` et `http://localhost:<port>/api/`, une par ligne (`Front: ...`, `API: ...`). Le port est publié sur 127.0.0.1 seulement ; les HTTPRoute locales nomment l'hôte `localhost`, parce que Gateway API refuse une IP dans `hostnames` (écart 141) ;
- la durée de chaque étape, une ligne `Step <nom>: <n> s.` dans l'ordre du plan (preflight, cluster, mirror, secrets, platform, flux en profil standard seulement, images, application, database, identity-database en profil standard seulement, cache, identity en profil standard seulement, ready), puis `Total: <n> s.` en dernière ligne de durée (FR-015) ;
- la taille du volume du miroir, `Mirror volume <nom>: <taille>.`.

Comportements attendus :

| Situation | Comportement |
| --- | --- |
| Environnement existant | repris : rien de recréé, Secrets et données gardés. Le conteneur du miroir reste s'il tourne avec l'image et la configuration du lancement, sur le réseau `kind` : `task up` écrit `Mirror: container <nom> kept`. Il est recréé, avec la raison dite (`Mirror: container <nom> is recreated, <raison>`), si l'image ou la configuration a changé, s'il est arrêté, s'il est hors du réseau `kind` ou s'il vient d'une version sans empreinte de lancement (P06, E09) |
| Registre public lent | l'attente d'une étape qui tire une image (`platform`, `flux`, `database`, `cache`, `identity`, `ready`) suit le tirage : elle ne s'arrête pas sur la limite de l'étape tant que des octets arrivent au nœud et au miroir, ou qu'un tirage se termine, et elle dit toutes les 60 s qu'elle continue. Elle s'arrête après 300 s sans progrès, ou à 3600 s au plus, plafond des attentes de tirage d'une étape. Le message nomme l'étape, l'image et le registre, et dit que le miroir garde ce qu'il a reçu : relancer `task up` reprend (P08) |
| Registre public qui limite ou injoignable | échec dans un délai borné, qui nomme l'étape, l'image et le registre : une erreur de tirage qui dure 60 s sans qu'aucun octet n'arrive, ou, pour une étape sans tirage, la limite de l'étape (P08) |
| Premier démarrage sans réseau | échec qui nomme le registre et l'image, et dit que le premier démarrage demande le réseau (E28 : 98 s sur le poste d'essai) |
| Volume du miroir fait pour un autre utilisateur | arrêt qui nomme le volume et propose `task down`, `task mirror:purge`, puis `task up` (P06) |
| Volume de la base présent sans ses Secrets | arrêt ; le message propose de supprimer les deux. En profil standard, le rôle de Keycloak, qui vit dans le volume, compte : `idp-db` absent alors que le rôle existe arrête `task up` de la même façon |
| Redémarrage sans réseau après un premier démarrage | succès par le miroir (FR-016) |

## `task access`

Affiche dans le terminal les adresses de l'environnement démarré et ses identifiants locaux (visite guidée du README, T154). Sortie, une valeur par ligne : `Front:`, `API:`, `API readiness:` ; si le cluster fait tourner Mailpit, `Mailpit:` puis `user:` et `password:` lus dans `mail-ui-auth` ; si le cluster fait tourner Keycloak, `Keycloak console:` puis `user:` et `password:` lus dans `idp-admin`, et `Account page of the realm app:`. En profil lite, rien de Mailpit ni de Keycloak. Le port est celui que la gateway publie sur l'hôte.

Exception à la règle commune « une tâche qui manipule un secret n'affiche ni ses commandes ni ses valeurs » : c'est la seule commande qui affiche une valeur, et seulement parce que la personne qui suit la visite la demande (demande de Lucas relayée par le DSI le 2026-12-01, à relire par [SECU]). Chaque identifiant est lu dans son Secret avec le kubeconfig et le contexte du projet, gardé en mémoire, écrit sur la sortie standard du terminal et nulle part ailleurs : aucun fichier, aucun argument de commande, aucune trace. La tâche est silencieuse, et le texte est construit en entier avant la première ligne écrite, si bien qu'un Secret illisible n'en imprime aucun. Elle ne crée, ne modifie ni ne supprime rien dans le cluster.

Borne d'usage (relecture [SECU] du 2026-12-01) : `task access` sert à une personne devant un terminal, et à elle seule. Aucun autre script, aucune tâche, aucun workflow de CI ne l'appelle ni n'appelle `local/scripts/access.sh`, hors E32 (qui compare les valeurs en mémoire sans les montrer) et S41 (qui le joue sur un `kubectl` de remplacement) : S41 refuse tout autre appelant dans le Taskfile racine, `local/`, `gcp/`, `tests/` et `.github/`. On ne la lance pas pendant un partage d'écran ni un enregistrement. Un agent ne la lance pas non plus : la sortie d'une commande qu'il lance entre dans son contexte et dans ses transcripts (règle de refus à poser par le DSI dans `.claude/settings.json`).

| Situation | Comportement |
| --- | --- |
| Pas de kubeconfig du projet | une phrase sur la sortie d'erreur qui nomme le fichier et dit de lancer `task up`, code non nul, aucun appel au cluster |
| Cluster qui ne répond pas, ou namespace absent | une phrase qui dit de lancer `task up`, code non nul, rien sur la sortie standard |
| Secret d'un composant présent illisible ou vide | une phrase qui nomme le Secret, code non nul, aucun identifiant imprimé |

## `task reload`

Reconstruit les images de l'API et du front dont les sources ont changé, les charge et réapplique les manifests. Mêmes étapes que `task up`, définies une seule fois. Ne redémarre pas la base et ne touche pas ses données. Sans modification, laisse les mêmes objets, étiquettes d'image mises à part.

## `task down`

Retire le conteneur du miroir, après contrôle de son nom, de son étiquette et de son image, puis supprime le cluster. Garde le volume du miroir. Affiche ce qui reste sur le poste : le volume du miroir et sa taille, les images du cache du moteur (image de nœud, image du miroir, images de base des constructions), et la commande qui retire le miroir.

## `task app:down`

Garde le cluster. En profil standard, suspend d'abord la liaison de Flux, si elle ne l'est pas déjà (`local/scripts/flux.sh suspend`, qui ne fait rien dans un cluster sans Flux) : elle est livrée suspendue tant que la question 1 de l'ADR-010 reste ouverte. Retire le conteneur du miroir comme `task down`, puis supprime le namespace de l'application, avec la base, son volume et ses Secrets. Le `task up` suivant réutilise le cluster sans tirer d'image et tire de nouveaux Secrets. Affiche la mémoire que garde le cluster.

## `task mirror:purge`

Dit d'abord que le `task up` suivant demandera le réseau, puis supprime le volume du miroir. Ne touche à aucun autre volume.

## Commandes de vérification

| Commande | Contenu | Cluster | Contrôles |
| --- | --- | --- | --- |
| `task test` | tests unitaires de l'API et du front, tests de la décision du scan | non | U01 à U03 |
| `task check` | contrôles statiques, rendus et parité, contrôles préalables simulés, inventaire, politique et exceptions du scan | non | S01 à S23, S25 à S28, S30 à S33, P01 à P06 |
| `task test:e2e` | tests sur kind du profil courant | oui, créé et supprimé | E01 à E09, E11 à E24 selon le profil |
| `task test:offline` | T2 du profil courant, volume du miroir, miroir sous un UID non root, premier démarrage sans registre ; demande le réseau pour ses premiers démarrages, puis coupe les registres dans une copie du dépôt | oui, créé et supprimé | E10, E20, E23, E28 |
| `task test:images` | relevé des images en marche, SBOM des images construites, scan de l'inventaire du profil courant ; demande le réseau pour la base de vulnérabilités | oui, déjà démarré | E25 à E27 |
| `task gcp:validate` | init en lecture seule du verrou, puis validation | non | S14 |
| `task gcp:policy` | politiques conftest sur le HCL et les manifests `gcp` | non | S15, S16 |
| `task gcp:scan` | Trivy sur le HCL | non | S15 |

Aucune commande `gcp:plan`, `gcp:apply` ni `gcp:destroy` n'est livrée en phase 2. La destruction en deux temps de l'ADR-008 (condition 10) est décrite au README pour plus tard, et reste une action de l'utilisateur.
