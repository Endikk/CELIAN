# Blueprint SaaS B2B

Cette page décrit le blueprint SaaS B2B de CELIAN qui a généré ce projet : une API .NET réduite à deux contrôles de santé et à un exemple de notes, un front React, Postgres et un cache Valkey, pour deux cibles : un cluster kind sur le poste et GCP. Le blueprint tient cette page à jour (`copier update`) : n'y écrivez pas, le `README.md` du projet est fait pour ça.

Les renvois à des ADR, à des specs, à des recherches (RS) et à des écarts (E suivi d'un numéro) désignent les documents de CELIAN, <https://github.com/Endikk/CELIAN>. Ils ne sont pas dans ce dépôt.

## Champs ouverts

Le catalogue de CELIAN laisse ces champs ouverts pour les options retenues. Ils ne bloquent pas la génération. Le même relevé est dans le `README.md` du projet, avec la personne qui ferme chaque champ.

- `cache` sur `local` : `client-acl-tls`, à fermer par l'équipe du projet
- `cache` sur `local` : `netpol-kind`, à fermer par l'équipe du projet
- `cache` sur `local` : `sizing-measure`, à fermer par la personne qui suit les coûts
- `gitops` sur `local` : `flux-controllers`, à fermer par l'équipe du projet
- `gitops` sur `local` : `flux-source`, à fermer par la personne qui lance le premier apply
- `identity` sur `local` : `chemin-interne-api`, à fermer par l'équipe du projet
- `identity` sur `local` : `memoire-limite`, à fermer par la personne qui suit les coûts
- `identity` sur `local` : `networkpolicy-kind`, à fermer par l'équipe du projet
- `identity` sur `local` : `quay-via-zot`, à fermer par l'équipe du projet
- `identity` sur `local` : `root-fs-lecture`, à fermer par l'équipe du projet
- `kubernetes-cluster` sur `local` : `mirror-layout`, à fermer par l'équipe du projet
- `kubernetes-cluster` sur `local` : `nonroot-uid`, à fermer par l'équipe du projet
- `test-mail` sur `local` : `limites-memoire`, à fermer par la personne qui suit les coûts
- `test-mail` sur `local` : `netpol-kind`, à fermer par l'équipe du projet
- `test-mail` sur `local` : `scan-trivy`, à fermer par le relecteur sécurité
- `test-mail` sur `local` : `version-1-34-1`, à fermer par l'équipe du projet
- `test-mail` sur `local` : `webroot-gateway`, à fermer par l'équipe du projet
- `cache` sur `gcp` : `auth-policy`, à fermer par le relecteur sécurité
- `cache` sur `gcp` : `client-tls`, à fermer par l'équipe du projet
- `cache` sur `gcp` : `engine-version`, à fermer par l'équipe du projet
- `cache` sur `gcp` : `price`, à fermer par la personne qui lance le premier apply
- `cache` sur `gcp` : `psc-ports`, à fermer par l'équipe du projet
- `cache` sur `gcp` : `token-producer`, à fermer par l'équipe du projet
- `gateway` sur `gcp` : `gateway-class`, à fermer par l'équipe du projet
- `gitops` sur `gcp` : `configmanagement-api`, à fermer par l'équipe du projet
- `gitops` sur `gcp` : `metrics-export`, à fermer par l'équipe du projet
- `gitops` sur `gcp` : `pod-billing`, à fermer par la personne qui suit les coûts
- `gitops` sur `gcp` : `x86-nodes`, à fermer par l'équipe du projet
- `secrets` sur `gcp` : `existing-secret`, à fermer par l'équipe du projet
- `secrets` sur `gcp` : `secret-region`, à fermer par l'équipe du projet
- `secrets` sur `gcp` : `sync-billing`, à fermer par la personne qui suit les coûts

## État

Le profil lite démarre de bout en bout. `task up` crée le cluster kind, le miroir de registres, la plate-forme Envoy Gateway, la base, le cache, l'API et le front, puis attend que tout réponde. Le profil standard y ajoute Flux, dont la liaison est suspendue (voir « Profils lite et standard »). `task reload`, `task down`, `task app:down` et `task mirror:purge` sont livrés. La cible GCP est du code OpenTofu vérifié sans identifiant cloud, et rien ne la déploie.

Ce qui manque encore est signalé dans le texte, avec l'étape de la spécification ([`spec.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/spec.md)) qui le livre.

## Prérequis de `task up`

Le dépôt demande un moteur de conteneurs local et quatre autres outils. `task up` vérifie les points du second tableau avant de créer quoi que ce soit, dans l'ordre du tableau, et s'arrête au premier qui manque en donnant ce qu'il a trouvé et ce qu'il attend. La section « Dépannage » reprend chaque refus.

### Outils

| Outil | Version | Licence | Lu le | Source |
| --- | --- | --- | --- | --- |
| Docker Engine | 28.0.0 ou plus, sous Linux | Apache-2.0 | 2026-11-26 | <https://docs.docker.com/engine/> |
| kind | 0.33.0 exactement | Apache-2.0 | 2026-11-26 | <https://github.com/kubernetes-sigs/kind> |
| kubectl | 1.35 à 1.37 | Apache-2.0 | 2026-11-26 | <https://kubernetes.io/releases/version-skew-policy/> |
| Task | 3.54.0 | MIT | 2026-11-26 | <https://github.com/go-task/task> |
| Git | aucune version exigée | GPL-2.0 | 2026-11-26 | <https://git-scm.com/about> |

Docker Engine passe en premier parce que c'est le moteur libre. Les versions viennent des fichiers du dépôt : `local/scripts/lib/preflight-checks.sh` pour kind et Docker Engine, `platform.yaml` pour la mineure de kubectl (celle du cluster, 1.36, à une mineure près), `tests/tools/install.sh` pour Task. La CI de CELIAN installe kubectl v1.36.7. Le poste de mesure fait tourner Docker 29.8.2 et kubectl v1.37.1 (relevé du 2026-11-24).

Sous macOS, le moteur tourne dans une machine virtuelle, et aucun moteur libre n'est validé sous macOS pour l'instant : le risque R-26 reste ouvert, et un benchmark de Colima et de Podman est prévu avant la phase 6. Le poste de mesure utilise OrbStack, qui n'est pas libre. Docker Desktop est payant pour une entreprise de plus de 250 salariés ou de plus de 10 millions de dollars de chiffre d'affaires annuel (page de Docker lue le 2026-11-26). Podman est documenté par kind, mais personne ne l'a évalué ici, et sous Linux la règle des 28.0.0 le refuserait : il répond derrière `docker` avec sa propre version.

Les licences viennent des pages citées et des dépôts officiels, lus à la date du tableau. L'API de GitHub ne tranche pas la licence de Git (réponse NOASSERTION) : la page de Git fait foi.

kubectl s'installe par la page officielle (<https://kubernetes.io/docs/tasks/tools/>) ; le fichier `.sha256` publié à côté du binaire sert à vérifier la somme.

### Contrôles de `task up`

| Contrôle | Attendu |
| --- | --- |
| Moteur de conteneurs | local, joint par la commande `docker` à travers un socket unix (un contexte `tcp://` ou `ssh://`, ou `DOCKER_HOST` vers une autre machine, est refusé) ; `docker info` répond en moins de 10 s |
| kind | 0.33.0 exactement (ADR-004) |
| kubectl | 1.35 à 1.37, une mineure autour de celle du cluster, 1.36 dans `platform.yaml` (ADR-006) |
| `openssl` et `awk` | sur le `PATH`, seulement cherchés, jamais lancés par ces contrôles : `task up` fabrique avec eux la clé et le certificat du Secret `gateway-tls`, sans fichier. macOS fournit les deux ; sous Linux, `openssl` est le paquet de la distribution |
| Docker Engine, sous Linux seulement | 28.0.0 ou plus (ADR-011) |
| Mémoire déclarée par le moteur | 2048 Mio pour le profil lite, 3584 Mio pour le standard. Sous macOS, elle désigne la mémoire de la machine virtuelle du moteur (ADR-004) |
| Ports de l'hôte | libres en 127.0.0.1 : 18080 pour HTTP, 18443 pour HTTPS |

### Outils de `task check`

`task check` demande Task, conftest, OpenTofu et Trivy, et Betterleaks pour le contrôle S38, qui le lance sur un corpus de faux secrets (`install.sh <dossier> betterleaks`, hors de l'installation par défaut). `tests/tools/install.sh <dossier>` les installe dans le dossier donné, après avoir vérifié le SHA-256 de chaque archive contre `tests/tools/SHA256SUMS`. La signature de `checksums.txt` de Betterleaks se vérifie à l'épinglage (`tests/tools/verify-betterleaks-signature.sh`), sur les fichiers rangés à côté de `install.sh` ; `install.sh` vérifie la somme de l'archive à chaque run. Le dossier se met ensuite dans le `PATH`. `task test` demande Docker : les tests de l'API et du front tournent dans leurs images de construction, sans SDK .NET ni Node.js sur le poste.

| Outil | Version | Licence | Lu le | Source |
| --- | --- | --- | --- | --- |
| conftest | 0.71.1 | Apache-2.0 | 2026-11-23 | <https://github.com/open-policy-agent/conftest/blob/v0.71.1/LICENSE> |
| OpenTofu | 1.13.10 | MPL-2.0 | 2026-12-05 | <https://github.com/opentofu/opentofu> |
| Trivy | 0.76.2 | Apache-2.0 | 2026-11-23 | <https://github.com/aquasecurity/trivy> |

### Installer kind

Installez kind 0.33.0 depuis la page officielle (<https://kind.sigs.k8s.io/docs/user/quick-start/>, lue le 2026-11-26), puis comparez la somme SHA-256 du binaire à ce tableau avant de le lancer. Les sommes sont celles du catalogue de CELIAN (brique `kubernetes-cluster`, relevées le 2026-11-19). La somme que kind publie dans la même release ne protège que de la corruption : qui remplace le binaire remplace aussi cette somme. Le tableau, versionné ici, garde l'autre copie.

| Plateforme | SHA-256 |
| --- | --- |
| darwin-arm64 | `0c8c7dbe5e23594a198b786c4bc13dacc101fa6196b0cb0b23a1ca44e61f4b4f` |
| darwin-amd64 | `5a99f26f57246dc9319dd294803313197a0f34d33c525b3ea8b655db5916ece0` |
| linux-amd64 | `aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d` |
| linux-arm64 | `20022bee6cfcd5086cb7234d218e3454e6090022f2a8f55d1fa7fcf42c3867a2` |

```text
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.33.0/kind-darwin-arm64
shasum -a 256 ./kind
```

Remplacez `darwin-arm64` par votre plateforme, et `shasum -a 256` par `sha256sum` sous Linux. Si la somme affichée diffère de celle du tableau, supprimez le fichier. Sinon, `chmod +x ./kind`, puis déplacez-le dans un dossier du `PATH`. `task up` compare ensuite la version de `kind version`, et s'arrête sur tout autre numéro que 0.33.0.

### Profil et mémoire

Le profil se choisit sur la mémoire que déclare le moteur, lue par `docker info`. La mémoire physique du poste ne compte pas. `PROFILE=lite task up`, ou `task up PROFILE=lite`, force un profil sous les mêmes contrôles. kind n'a aucun réglage de mémoire par nœud : les deux seuils sont des planchers de contrôle, le cluster n'est pas bridé. Ce que déclare une machine virtuelle réglée à 2,0 Gio n'est pas mesuré : si elle déclare moins de 2048 Mio, `task up` la refuse.

## Démarrer

```text
task up
```

Depuis la racine du dépôt, `task up` enchaîne : contrôles préalables, cluster, miroir de registres, namespace et Secrets, plate-forme, images de l'API et du front, application, base, cache, attente de « prêt ». Chaque étape imprime `Step <nom>: <n> s.`, la dernière ligne de durée est `Total: <n> s.`, et la taille du volume du miroir suit. Relancé, il reprend l'environnement : rien n'est recréé, les Secrets et les données sont gardés.

Le premier démarrage demande le réseau : il tire les images, que le miroir sert ensuite. Sur le poste de mesure (Mac arm64, OrbStack, Docker 29.8.2, kind 0.33.0, mesure du 2026-11-26), un premier `task up` avec le cache de construction du moteur et l'image de nœud déjà présents a duré 85 s, un démarrage à chaud 25 s, et le volume du miroir pesait 301,2 MB. Un poste sans cache de construction n'est pas mesuré. Les durées ne sont pas une promesse : elles dépendent du poste, du réseau et des registres. Sur une connexion lente, `task up` suit les tirages tant que des octets arrivent et ne s'arrête qu'après 300 s sans progrès, ou à 3600 s au plus par étape, en nommant l'étape, l'image et le registre. Relancé, il garde le conteneur du miroir, donc ce que celui-ci a déjà reçu.

Même poste, profil standard, premier relevé du 2026-12-01, avant le correctif du démarrage à froid : le premier démarrage a demandé quatre `task up` et 2 515 s jusqu'au premier succès. Les trois premiers s'étaient arrêtés sur la limite fixe de 300 s d'une étape, la connexion ne dépassant pas 6,1 Mbit/s sur ghcr.io et docker.io (borne haute de l'interface, qui surestime : E17-13). Ces arrêts et la coupure du miroir à chaque `task up` (E17-1, E17-2) sont corrigés : l'attente suit désormais le tirage et le miroir en marche est gardé. Le détail est dans le rapport de démo ([`demo-report.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/demo-report.md)).

Seconde série du 2026-12-01, avec le correctif du démarrage à froid, mêmes outils, poste de développement (caches du moteur et de construction présents, Wi-Fi) : chaque démarrage à froid tient en un seul `task up`. Profil lite : 262 s et 225 s à froid, 54 s et 63 s à chaud, volume du miroir de 301,2 MB, nœud à 1 234 Mio au plus. Profil standard : 813 s et 940 s à froid, 88 s à chaud, volume de 820 MB, nœud à 2 151 Mio au plus. Le critère de 15 minutes tient donc une fois sur deux au standard sur cette connexion. Le miroir tire à 4,6 à 9,7 Mbit/s même quand la ligne en donne davantage : la durée suit la chaîne des synchronisations de zot (E17-13). Sur un moteur plafonné à 2 979 Mio, le contrôle préalable retient le lite de lui-même et `task up` aboutit en 68 s ; aucun essai n'a eu lieu sur un vrai portable de 8 Gio.

Quand un tirage échoue ou se voit limité, les étapes d'attente de pod (Flux, plate-forme, base, cache, identité, prêt) nomment l'étape, l'image et son registre. Un premier démarrage interrompu avant la fin des synchronisations de zot peut laisser un miroir incomplet : le volume affiché en fin de `task up` n'est pas toujours final (E17-14), et FR-016 n'a pas de test après un démarrage interrompu. Le redémarrage sans réseau est joué par `task test:offline`, qui ne rejoue qu'un premier démarrage sans interruption.

## Ce que vous voyez, et où

`task up` finit par deux lignes :

```text
Front: http://localhost:18080/
API: http://localhost:18080/api/
```

Le port est publié sur 127.0.0.1 seulement, et rien n'écoute ailleurs que sur la boucle locale. Les routes de la gateway nomment l'hôte `localhost`, parce que Gateway API refuse une adresse IP dans `hostnames`. Une requête qui porte un autre `Host` reçoit 404, ce qui ferme la voie du rebinding DNS. Le port n'est pas publié en IPv6 : le navigateur doit résoudre `localhost` vers 127.0.0.1, ou y retomber. Cela a été essayé en bash, pas dans un navigateur.

L'écouteur HTTPS (port 18443 de l'hôte, en 127.0.0.1) sert un certificat auto-signé : un navigateur le refuse et affiche un avertissement, ce qui est voulu. La section « Sécurité » dit quoi en faire.

En profil standard, Mailpit capte les mails envoyés dans le cluster et les montre dans une interface web : `http://localhost:18080/mail/`, par la même gateway, donc sur 127.0.0.1 seulement. Son API est sous `/mail/api/v1/`, et `/api` reste celle de l'exemple. L'interface demande un identifiant : l'utilisateur `mailpit` et le mot de passe que `task up` a tiré. Pour les lire sans les écrire dans un fichier, `task access` les affiche dans le terminal, avec toutes les adresses (front, API, Mailpit, console et page de compte de Keycloak) :

```text
task access
```

La commande lit chaque identifiant dans son Secret, avec le kubeconfig et le contexte du projet, et ne crée, ne modifie ni ne supprime rien. Sans cluster, elle s'arrête en une phrase qui dit de lancer `task up`. En profil lite, elle n'imprime que le front et l'API : Mailpit et Keycloak n'y existent pas.

Le SMTP est le Service `mailpit`, port 1025, sans authentification ni TLS, et Mailpit ne sort pas du cluster : une NetworkPolicy n'admet que Keycloak et le pod de test, et ne laisse au pod de Mailpit aucune connexion sortante. Rien ne sort donc de Mailpit, et la vérification des liens et la capture d'écran de l'interface échouent, ce qui est voulu. Les mails captés se perdent au redémarrage du pod : la base est un fichier temporaire, borné à 50 messages de 1 Mo. Le profil lite n'a pas de Mailpit.

Le realm `app` de Keycloak envoie ses mails à ce Service : le Job `idp-setup` en pose le serveur SMTP à chaque `task up` (hôte `mailpit`, port 1025, sans authentification ni TLS, expéditeur `keycloak@saas-b2b.invalid`, sur un domaine réservé qui ne désigne aucune vraie adresse). Le fichier du realm n'en porte aucun, pour qu'aucun réglage de messagerie capable de contenir un identifiant ne soit livré avec lui. La NetworkPolicy de Keycloak ne couvre que l'entrée : Keycloak lui-même peut sortir vers Internet, et un hôte SMTP changé dans la console enverrait ses mails dehors. L'absence de règle de sortie pour Keycloak est un risque ouvert, laissé à la GATE 2 (écart E17-28).

Le front affiche l'écran Notes : un formulaire d'ajout avec son état de chargement et ses erreurs par champ, la dernière note lue avec sa provenance (« Served from the cache » ou « Served from the database »), et la liste des notes les plus récentes. Les textes de l'écran sont en anglais, comme ceux des erreurs de l'API.

La connexion dépend du profil. En profil standard, le front envoie vers Keycloak (code d'autorisation avec PKCE S256, client public `saas-b2b-front`, retour sur `/`) : la page de connexion est celle de Keycloak, et le royaume `app` laisse n'importe qui s'inscrire, sans mail à confirmer. Une fois connecté, un bouton `Sign out` apparaît en haut de l'écran Notes, et chaque appel de `/api` porte le jeton. Le jeton n'est écrit dans aucun stockage du navigateur : il vit dans la mémoire de la page, et recharger la page relance une connexion par redirection, que la session de Keycloak rend sans saisie. Une note appartient à celui qui l'a écrite : un autre compte reçoit 404 pour son identifiant. En profil lite, il n'y a aucune connexion : l'écran Notes s'ouvre tout de suite sous une bannière rouge qui dit que l'authentification est coupée, et l'API traite chaque appel comme venant d'un seul utilisateur. Ces deux comportements viennent de `AUTH_MODE` (`Enforce` en standard, `Disabled` en lite), qui ne se règle pas à la main : `task up` le pose avec le profil. Le parcours dans un vrai navigateur n'est pas automatisé : il se vérifie à la main (D06), et la connexion réelle de l'API est jouée sur kind par E32.

| Route | Rôle |
| --- | --- |
| `GET /api/healthz` | processus vivant ; ne touche ni la base ni le cache |
| `GET /api/readyz` | 200 si la base et le cache répondent, 503 sinon, sans détail de l'erreur |
| `POST /api/notes` | écrit une note de 1 à 500 caractères pour l'utilisateur du jeton ; 201, 400, 401 sans jeton valide, 413 au-delà de 16 Kio, 415 hors JSON |
| `GET /api/notes/{id}` | lit une note par le cache d'abord ; `servedFrom` vaut `cache` ou `database` |
| `GET /api/notes?limit=<n>` | liste de 1 à 50 notes, de la plus récente à la plus ancienne, depuis la base |

Le cluster a son propre kubeconfig, `$HOME/.kube/kind-saas-b2b`, contexte `kind-saas-b2b`, namespace `saas-b2b`. Les commandes du dépôt les nomment toujours, et ne touchent jamais le kubeconfig par défaut de l'utilisateur :

```text
kubectl --kubeconfig "$HOME/.kube/kind-saas-b2b" --context kind-saas-b2b --namespace saas-b2b get pods
```

## Visite guidée

Un fil rouge de 10 à 15 minutes pour voir chaque pièce du profil standard tourner, sans rien savoir du dépôt. Il compte à partir d'un `task up` fini : le premier démarrage à froid est bien plus long (section « Démarrer »). Les adresses sont celles du port publié, 18080 ; `task access` imprime les vôtres. Aucun mot de passe n'est écrit ici, `task access` les affiche. En profil lite, seules les étapes 1 à 5 s'appliquent : Mailpit et Keycloak n'y existent pas.

1. Démarrez l'environnement, depuis la racine du dépôt : `task up`. Vous devez voir `Ready: the API and the front answer through the gateway.`, puis les lignes `Front:`, `API:` et `Mail:`, puis `Total: <n> s.`.

2. Affichez les adresses et les identifiants : `task access`. Vous obtenez l'adresse du front, celles de l'API et de `/api/readyz`, puis, pour Mailpit et pour la console Keycloak, une adresse suivie de deux lignes `user:` et `password:`, et enfin la page de compte du realm `app`. Gardez ce terminal sous les yeux : les étapes suivantes lui demandent ses valeurs.

3. Écrivez une note. Ouvrez `http://localhost:18080/`, tapez un texte de 1 à 500 caractères dans « Text of the note » et cliquez « Add note ». Le bouton passe par « Adding… », puis la note apparaît sous « Latest notes ».

4. Lisez-la deux fois. Cliquez « Read this note » sous la note : « Last read » montre le texte avec « Served from the database ». Cliquez une seconde fois : « Served from the cache ». C'est le comportement du code de l'API (`src/Api/Notes/NoteReader.cs`) : la lecture interroge d'abord le cache, et si la note n'y est pas, l'API la lit dans la base et la met en cache pour cinq minutes. L'écriture ne remplit pas le cache, donc la première lecture vient toujours de la base. Cinq minutes après, la lecture revient de la base.

5. Interrogez l'API dans le navigateur, avec `localhost` (la gateway répond 404 à `127.0.0.1`). `http://localhost:18080/api/readyz` répond `{"status":"ready","database":"ok","cache":"ok"}` (503 si la base ou le cache ne répondent pas). `http://localhost:18080/api/notes?limit=5` répond `{"items":[...]}`, jusqu'à cinq notes, la plus récente d'abord, chacune avec `id`, `body` et `createdAt`.

6. Ouvrez Mailpit : `http://localhost:18080/mail/`. Le navigateur demande un identifiant : saisissez l'utilisateur et le mot de passe de la ligne Mailpit de `task access`. L'interface s'ouvre sans message tant que rien n'a été envoyé.

7. Ouvrez la console de Keycloak : `http://localhost:18080/admin/`. Connectez-vous avec l'utilisateur et le mot de passe de la ligne « Keycloak console » de `task access` : c'est le compte d'amorçage, sur le realm `master`. Une fois dans la console, cliquez sur le nom du realm dans le menu et choisissez `app`, le realm de l'application. Le menu « Users » est vide : aucun compte n'est créé à l'avance.

8. Créez un compte : ouvrez `http://localhost:18080/realms/app/account`. La page de connexion du realm `app` propose le lien « Register » (l'inscription est ouverte). Renseignez les champs du profil que le formulaire demande. Pour l'adresse e-mail, `visiteur@demo.invalid` suffit : avec le serveur SMTP livré, le mail ne quitte pas le cluster. Choisissez un mot de passe, puis cliquez « Register ». Ce compte n'existe que dans ce cluster.

9. Faites envoyer un mail à ce compte depuis la console. Revenez dans la console de Keycloak, realm `app`, menu « Users », ouvrez le compte, onglet « Credentials », puis « Credential Reset » en haut à droite. Dans la fenêtre « Credentials Reset », ouvrez la liste « Reset action », choisissez « Verify Email », puis cliquez « Send Email ». Ces libellés sont ceux de la documentation de Keycloak 26.8.2, lue le 2026-12-01 (guide d'administration, vérification de l'adresse e-mail d'un utilisateur). Une erreur d'envoi apparaîtrait ici ; elle voudrait dire que le serveur SMTP du realm n'est pas posé, voir plus haut.

10. Voyez-le arriver dans Mailpit. Revenez à l'interface de Mailpit (rechargez la page si elle ne bouge pas) : un message de `keycloak@saas-b2b.invalid` est adressé à l'adresse du compte. Son lien commence par `http://localhost:18080/realms/app/` et s'ouvre dans le navigateur ; le suivre confirme l'adresse, ce que fait l'action « Verify Email ».

11. Éteignez : `task down` retire le conteneur du miroir et le cluster, et garde le volume du miroir, que le `task up` suivant réutilise.

Si une étape ne donne pas ce qui est dit, la section « Dépannage » plus bas liste les pannes connues. Le test E32 (`local/tests/e2e/e32-guided-tour.sh`) joue sur kind ce qui se joue sans navigateur : `task access` (étape 2), puis l'envoi de la même action « Verify Email » par l'API d'administration et l'arrivée du mail dans Mailpit (étapes 9 et 10). Les clics dans le navigateur ne sont rejoués par aucun test.

## Commandes

Une tâche qui manipule un secret n'affiche ni ses commandes ni ses valeurs, sauf `task access`, voir le contrat ([`contracts/task-cli.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/contracts/task-cli.md)). Une erreur tient en une phrase qui dit ce qui manque et quoi faire, avec un code de sortie non nul. Aucune commande ne contacte un cluster cloud ni un service payant.

| Commande | Effet |
| --- | --- |
| `task up` | démarre ou reprend l'environnement local |
| `task access` | affiche dans le terminal les adresses de l'environnement démarré et, en profil standard, les identifiants de Mailpit et de la console Keycloak, lus dans leurs Secrets ; n'écrit aucun fichier, n'agit pas sur le cluster ; sans cluster, s'arrête en une phrase ; à lancer à la main dans un terminal, jamais depuis un script, une tâche ou la CI, ni pendant un partage d'écran, puisqu'elle imprime des identifiants |
| `task reload` | reconstruit et recharge l'API et le front dont les sources ont changé ; la base et ses données ne sont pas touchées |
| `task down` | retire le conteneur du miroir, puis le cluster ; garde le volume du miroir et dit ce qui reste sur le poste |
| `task app:down` | garde le cluster ; en profil standard, suspend d'abord la liaison de Flux si elle ne l'est pas ; retire le miroir, puis le namespace de l'application avec la base, son volume et ses Secrets |
| `task mirror:purge` | retire le volume du miroir ; le `task up` suivant demande le réseau |
| `task check` | contrôles statiques de toutes les couches, OpenTofu compris, et contrôles préalables joués contre des binaires simulés ; ni cluster ni identifiant cloud |
| `task test` | tests unitaires de l'API, du front et de la décision du scan ; demande Docker |
| `task test:e2e` | tests sur kind du profil courant ; le cluster est créé, puis supprimé |
| `task test:offline` | tests sans registre public du profil courant ; le cluster est créé, puis supprimé ; ses premiers démarrages demandent le réseau |
| `task test:images` | demande un environnement démarré par `task up` ; relève les images en marche (E25), scanne l'inventaire du profil courant avec les images construites telles que le cluster les fait tourner (E27), vérifie le SBOM CycloneDX de chaque image construite (E26) ; demande le réseau pour la base de vulnérabilités |
| `task gcp:validate` | formate, initialise contre le verrou et valide les trois racines OpenTofu de la couche `gcp` (`gcp/envs/prod/`, `gcp/budget/`, `gcp/bootstrap/`) et ses modules, sans backend ni identifiant |
| `task gcp:test` | tests de plan de `gcp/envs/prod/` contre des providers simulés, sans compte Google Cloud ; vérifie aussi qu'ils échouent quand une valeur gardée est retournée (S40) |
| `task gcp:policy` | politiques conftest sur le HCL et les manifests de la couche `gcp` |
| `task gcp:scan` | Trivy sur le HCL |

`task test:e2e` refuse de démarrer, en nommant ce qui existe, si le cluster `saas-b2b`, le conteneur `saas-b2b-mirror` ou le volume `saas-b2b-mirror` sont déjà là : il ne retire jamais ce qu'il n'a pas créé. Mesure du 2026-11-26 sur le poste de mesure : 18 tests en 715 s.

`task test:images` ne construit, ne tague et ne retire aucune image : il lit les pods, les conteneurs du projet sur le moteur et les images que le cluster fait tourner. Il écrit les SBOM dans `IMAGES_SBOM_DIR`, un dossier neuf de l'exécution quand la variable n'existe pas. `task test:e2e` le lance seul, à la fin de la partie `a` (ou après tous les tests quand aucune partie n'est donnée), sur l'environnement complet, avant de retirer le cluster.

## Profils lite et standard

| Profil | Mémoire déclarée par le moteur | Contenu |
| --- | --- | --- |
| lite | 2048 Mio | kind, miroir de registres, Envoy Gateway, Postgres, cache, API, front |
| standard | 3584 Mio | le lite, plus Flux (quatre contrôleurs, liaison suspendue), Keycloak et Mailpit |

Le profil standard installe Flux 2.10.1 (CNCF, Apache-2.0) depuis un manifeste versionné dans `local/vendor/flux/`, vérifié contre son SHA-256 avant toute application, avec quatre contrôleurs : source, kustomize, helm et notification. Ses images sont désignées par condensat, tirées de `ghcr.io` par le miroir. Les options de verrouillage de l'ADR-010 sont posées : aucune référence entre namespaces, aucune base distante, un compte de service par défaut sans droit. La liaison de l'environnement local (`local/gitops/`) est livrée suspendue et sans objet source : Flux ne réconcilie rien, et `task up` et `task reload` restent seuls maîtres des objets de l'application, tant que ce que lit Flux sur le poste n'est pas tranché (ADR-010, question 1). Le compte de service de la liaison n'écrit que dans le namespace de l'application ; les deux contrôleurs qui réconcilient, `kustomize-controller` et `helm-controller`, gardent pourtant le droit `cluster-admin` que leur manifeste leur donne, et tous lisent les Secrets du cluster : écrire sur la branche suivie reviendrait à administrer le cluster (R-33).

Mesure du nœud avec toute la pile, profil standard (2026-12-01, poste de mesure, OrbStack, moteur déclarant 12 015 Mio) : pic de 2 261,0 Mio, repos de 1 992 à 2 170 Mio en moyenne sur deux minutes. Le plancher, le pic multiplié par 1,5 et arrondi au demi-gibioctet supérieur, donne 3 584 Mio : le seuil du standard est confirmé. Le seuil du lite n'a pas été remesuré. Aucun essai n'a eu lieu sur une machine virtuelle de 3,5 Gio, et le facteur 1,5 reste une hypothèse.

Les données de la base survivent à `task reload` et au retrait d'un pod. Elles survivent aussi à un redémarrage du nœud, cluster gardé : le 2026-12-01, trois passages sur trois de `docker stop` puis `docker start` du nœud du profil standard (le nœud est tué après les 10 s de grâce de Docker), puis `task up`, ont gardé les lignes écrites avant l'arrêt, avec le même pod et le même volume, et `task up` a repris l'environnement en 54 à 83 s. Un redémarrage du poste ou d'OrbStack, une mise en veille et le profil lite n'ont pas été essayés : le dépôt ne promet rien pour eux. `task down` et `task app:down` les suppriment avec le volume.

## Couches et cibles

Une couche de cible tient dans un seul dossier. Tout ce qui est hors de `local/` et de `gcp/` appartient à la couche commune, identique sur les deux cibles. Le détail est dans le contrat des couches ([`contracts/layers.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/contracts/layers.md)).

| Chemin | Couche | Contenu |
| --- | --- | --- |
| `local/` | `local` | kind, miroir de registres, plate-forme, données, tâches de démarrage |
| `gcp/` | `gcp` | OpenTofu, manifests de liaison et de secrets de GKE |
| tout le reste | commune | code de l'application, base et overlays Kustomize, conventions Git, README, tests et politiques communs |

La couche commune ne nomme aucun outil ni aucun fournisseur. Seule `local/` nomme kind, Envoy Gateway, zot ou Flux, et seule `gcp/` nomme un service de Google. Le contrôle S07 rend la couche commune, puis chaque cible, et refuse tout écart hors de la couche de cible, sauf `gatewayClassName` et `hostnames`.

Sur un cloud, la constitution de CELIAN laisse l'entretien choisir le mode d'hébergement de chaque brique : service managé, composant libre auto-hébergé, ou un mélange. Le golden repo construit une seule variante sur `gcp`, la variante managée : GKE Autopilot, Cloud SQL, Memorystore for Valkey et Secret Manager. Les variantes auto-hébergées n'y sont pas construites.

## Écarts entre les cibles

Liste tenue au fil des étapes (ENF-02). Seule la couche de cible change entre le poste et GCP, et ce tableau dit ce qui reste différent.

| Écart | Sur le poste | Sur GCP | Suivi |
| --- | --- | --- | --- |
| Privilèges de l'utilisateur de `db-auth` | propriétaire de la base `app`, sans autre attribut | membre de `cloudsqlsuperuser` : `CREATEROLE`, `CREATEDB`, triggers d'événement, réplication logique | R-39 ; vérifié au premier déploiement, durci après le MVP par un ADR |
| Secret `db-superuser` | existe, lu par le conteneur Postgres seulement, jamais par l'application | aucun : Cloud SQL ne donne pas de superutilisateur | ADR-012 ; Secret de couche, hors de la comparaison de parité |
| Mode de connexion à la base, `DATABASE_SSL_MODE` | `Disable` : le serveur local n'a pas TLS | `VerifyCA`, avec l'autorité de l'instance | S31 (`gcp/tests/static/s31-gcp-values.sh`) refuse `Disable`, `Allow`, `Prefer` et `Require` sur `gcp` |
| Version de Postgres | majeure 18 des deux côtés (`platform.yaml`) ; mineure 18.7 | mineure 18.6 sur Cloud SQL le 2026-11-20 | écart de mineure admis (ADR-012) |
| Sauvegarde, haute disponibilité, montée de majeure | aucune | sauvegardes de Cloud SQL activées ; haute disponibilité (`REGIONAL`) seulement pour la charge `large`, qui double le prix de l'instance | ADR-012, ADR-008 ; champ `load` de la spec, `gcp/README.md` (« La charge attendue ») |
| Réplicas de l'API et du front | 1, quelle que soit la charge | 1 pour `small` ; 2 pour `medium` et `large`, avec un PodDisruptionBudget et une répartition entre zones | champ `load` de la spec, `k8s/overlays/prod/` |
| Version de Kubernetes | mineure 1.36 (`platform.yaml`), image de nœud v1.36.4 | mineure 1.36, canal Regular | écart de correctif admis : GKE avance dans son canal (ADR-004) |
| Gateway | Envoy Gateway, CRD Gateway API v1.7.0 | GKE sert v1.5.0 à v1.6.0 selon sa version (ADR-005, relevé du 2026-11-19) | la couche commune n'emploie que des champs que GKE sert (ADR-005) ; sur `gcp`, la classe `gke-l7-global-external-managed` est le seul champ de la Gateway que la couche change (S07) |
| Hôte des routes | `localhost` | domaine de la spécification | pas écrit : la couche `gcp` garde `localhost` et S07 admet le changement de `hostnames` ; le domaine se règle avec le certificat ([écart 200 de `tasks.md`](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/tasks.md)) |
| Certificat de `gateway-tls` | auto-signé, fabriqué par `task up`, valable 365 jours | à trancher avec la classe de GKE | l'autorité de ce certificat n'entre jamais dans le magasin de confiance du poste ; sur `gcp`, aucun producteur n'est écrit : il attend l'écouteur HTTPS, et la voie proposée (certificat auto-signé) est à trancher par the security reviewer ([écart 200 de `tasks.md`](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/tasks.md)) |
| Secrets de l'application | créés par `task up` à partir de `/dev/urandom` | synchronisés depuis Secret Manager par GKE | ADR-007 |
| Cache : moteur | Valkey 9.1.4 dans le cluster, sans persistance | Memorystore for Valkey, ligne 9.1, un nœud sans réplica | le correctif servi par Memorystore n'est pas publié (ADR-015) |
| Cache : chiffrement, commandes, mémoire | pas de TLS, ACL plus stricte, `maxmemory 64mb` | TLS, liste de commandes bloquées de Memorystore, mémoire du type de nœud | le poste est plus strict, jamais moins (ADR-015) |
| GitOps : moteur et objets de liaison | Flux 2.10.1, en profil standard, liaison suspendue et sans source | Config Sync, service de GKE, un `RootSync` par environnement | ADR-010 ; les deux moteurs lisent la même base Kustomize et les mêmes overlays, seuls les objets de liaison de la couche changent |
| GitOps : version de Kustomize | v5.8.1, celle que `kustomize-controller` v1.10.2 fige | v5.4.2-gke.11 dans Config Sync 1.25.2 | S09 rend chaque overlay avec les deux et refuse tout écart ; la version de Google n'est pas publiée sur GitHub, le contrôle utilise la v5.4.2 amont qui en est la base |
| GitOps : droits de la réconciliation | le compte de service de la liaison écrit dans le namespace de l'application seulement ; `kustomize-controller` et `helm-controller` gardent `cluster-admin` par leur manifeste | `roleRefs` de chaque `RootSync` vers un rôle limité à son namespace | ADR-010, condition 3 ; E15 interroge les droits du compte sans réveiller la liaison |
| GitOps : interrogation de Git, dérive, montée de version | sans objet : aucune source n'est livrée ; Flux se met à jour par Renovate, après un relevé à la main du manifeste | Config Sync interroge Git toutes les 15 s, offre une prévention de dérive par webhook sans équivalent vérifié côté Flux, et se monte de version à la main, même sur GKE | ADR-010, R-32 |
| GitOps : images signées | les images de Flux sont désignées par condensat ; la signature cosign n'est pas vérifiée | aucune signature des images de Config Sync trouvée : `verifyImages` devra exclure ses namespaces | ADR-010, condition 8, à reprendre quand les politiques Kyverno entrent |
| Fournisseur d'identité | Keycloak 26.8.2 (CNCF), une réplique en profil standard, dans le Postgres partagé avec sa base et son rôle | Identity Platform, service de Google | ADR-013 et ADR-019 ; le profil lite n'en a pas : l'API y tourne avec `AUTH_MODE: Disabled`, sans vérifier aucun jeton, sous un sujet fixe, et le front affiche une bannière ; en standard l'API refuse tout appel sans jeton valide, sauf la santé ; l'adresse des clés de Keycloak est en HTTP à l'intérieur du cluster (`AUTH_KEYS_ALLOW_HTTP`, réglage de la couche `local` seule) ; le jeton du front reste en mémoire du navigateur, donc un rechargement de la page relance une connexion par redirection ; le royaume modifié n'atteint pas un cluster existant sans recréer la base |
| Chemins d'identité | `/realms`, `/resources` et `/admin` de Keycloak par la Gateway, sur 127.0.0.1 | aucune route d'identité | écart voulu (ADR-005, condition 5 ; ADR-013, question 2) ; la page de Keycloak sur les proxys inverses déconseille d'exposer `/admin/` et `/realms/master/` |
| Transport de Keycloak | HTTP du proxy au pod, HTTP vers Postgres sans TLS mesuré, aucun en-tête de proxy accepté | HTTPS de Google | écart voulu (ADR-013, conditions 4, 9 et 16) |
| Compte d'amorçage et Secrets de l'identité | `idp-admin`, `idp-db`, créés par `task up` ; compte `temp-admin` temporaire | aucun | Secrets de couche, hors de la comparaison de parité (ADR-013, condition 6) |
| Signature de l'image de Keycloak | image de `quay.io/keycloak/keycloak` sans signature, figée par condensat | sans objet | dérogation datée à ENF-03, relue au plus tard le 2027-05-23 (ADR-013) |
| Serveur de mails de test | Mailpit 1.34.0, profil standard seulement ; interface et API sous `/mail/` de la gateway | Aucun serveur de mails de test sur GCP ; l'hôte SMTP est un réglage du projet | ADR-014 ; Identity Platform envoie lui-même les mails des parcours de connexion (méthode `DEFAULT`), vers de vraies adresses |
| Secret `mail-ui-auth` | existe en profil standard, lu par Mailpit seulement | aucun : rien de Mailpit sur GCP | ADR-014 ; Secret de couche, hors de la comparaison de parité |
| Route `/mail` | HTTPRoute `mail` de la couche `local`, sur la Gateway commune | aucune | écart voulu que la condition 5 de l'ADR-005 admet, par l'ADR-014 et cette ligne |

Le cache ne persiste rien sur les deux cibles : ses données se perdent au redémarrage du pod sur le poste, et Memorystore n'a ni persistance ni sauvegarde. En standard et sur GCP, l'API vérifie chaque jeton (ADR-019) ; le fournisseur de connexion du front sur GCP n'est pas livré (T180), donc aucun déploiement réel sur GCP ne se fait avant lui.

## Couche GCP

`gcp/envs/prod/` décrit la cible GCP en OpenTofu : réseau privé, GKE Autopilot, Cloud SQL, Memorystore for Valkey, Artifact Registry, Secret Manager et Config Sync, une brique par module de `gcp/modules/`. `gcp/bootstrap/` est la racine qu'on lance en premier, une seule fois : les API de base, le bucket de l'état, la clé Cloud KMS qui le chiffre, et l'identité de la CI par fédération, sans clé, sur un compte en lecture seule. Le guide pas à pas, sur un projet neuf, est dans [gcp/README.md](../gcp/README.md). `gcp/budget/` est une racine à part qui porte l'alerte budget du projet. Elle prévient, elle ne plafonne rien, et les coûts arrivent en retard à la facturation. [Son README](../gcp/budget/README.md) dit comment l'appliquer : à la main, avant la racine principale, par une identité distincte, et la détruire en dernier.

Rien dans ce dépôt ne déploie la cible GCP. Aucune tâche ne lance de plan, d'apply ni de destroy, aucun workflow ne lance d'apply ni de destroy, et un seul, `gcp-plan.yml`, lance un `tofu plan`, sur une PR, en lecture seule : S17 le vérifie. `task gcp:validate`, `task gcp:test`, `task gcp:policy` et `task gcp:scan` tournent sans identifiant cloud, et `task check` les lance aussi. Les tests de plan de `gcp:test` jouent des providers simulés : ce qu'ils prouvent et ce qu'ils laissent ouvert est dans [`gcp/README.md`](../gcp/README.md). Pour déployer dans un projet GCP qui contient déjà un réseau, un cluster, une instance ou des secrets, voir la section « Projet existant » du même fichier. Une action payante, création de ressources comprise, attend l'accord explicite de l'équipe du projet et un budget validé.

`gcp/k8s/` porte la couche Kubernetes de la cible. `gcp/k8s/prod/` compose l'overlay `prod` de la couche commune et le composant `gcp/k8s/component/` : la classe de la Gateway de GKE, les `SecretSync` qui créent `db-auth` et `cache-auth` depuis Secret Manager, le ServiceAccount qui les lit, et la règle d'admission qui refuse un pod sans `requests` (`gcp/k8s/admission/`). Config Sync rend ce dossier. Son `RootSync` et les rôles de son réconciliateur sont dans `gcp/k8s/bootstrap/`, que la personne qui déploie applique une fois, avec la clé de déploiement en lecture seule du dépôt dans le Secret `git-creds` que le dépôt ne contient jamais. Le réconciliateur n'est pas lié à `cluster-admin` : il écrit dans `saas-b2b` et lit les kinds du rendu pour tout le cluster, S10 le vérifie. Les valeurs qui n'existent qu'après l'apply (hôte et autorité de Cloud SQL et de Memorystore, projet de Secret Manager) sont dans `gcp/k8s/values/`, écrites dans une PR relue ; leurs valeurs d'attente échouent fermées, et S31 refuse les dangereuses.

Cinq contrôles couvrent cette couche sans identifiant cloud : S10 (le `RootSync` et ses rôles), S16 (la règle d'admission), S31 (les valeurs), S33 (la somme du manifeste de Config Sync, vendoré dans `gcp/vendor/` avec ses images par condensat) et S07 étendu au rendu `gcp`. E16 (`gcp/tests/e16-configsync-kind.sh`) joue la couche sur un cluster kind avec Config Sync : la synchronisation, les droits du réconciliateur et le refus d'un pod sans `requests`. Il ne tourne que sur un runner x64, les images de Config Sync n'existant qu'en linux/amd64, donc dans le job `gcp-on-kind` de CELIAN et dans `.github/workflows/gcp-on-kind.yml` de ce projet. Sur kind, `SecretProviderClass` et `SecretSync` ont une CRD de remplacement qui accepte tout champ : le contrat de ces deux objets n'est pas prouvé hors de GKE ([écart 203 de `tasks.md`](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/tasks.md)).

Le cache a son producteur sur `gcp` : le secret `<nom>-cache-auth-password` de Secret Manager, le `SecretSync` `cache-auth` et la `SecretProviderClass` qui le lit, avec les mêmes nom, clé (`password`) et lecture par fichier que sur `local` (S07 et S31). Ce secret n'a pas de version. Le jeton d'authentification de Memorystore vient d'une ressource que le provider figé n'a pas : `google` 8.12.0 est la dernière release au 2026-11-30, et la ressource n'est dans aucune. La page de Google sur la synchronisation ne dit pas ce qui arrive sans version : si `cache-auth` n'est pas créé, le volume de l'API, qui n'est pas facultatif, l'empêche de démarrer, au lieu de la laisser partir sans mot de passe. À lire au premier apply. Le jeton ne se recopie pas à la main et aucun script ne remplit le secret.

À venir (étape 20, après la release du provider) : le jeton, son envoi à Secret Manager et la procédure de rotation. L'ordre prévu, à relire sur la page publiée, est de déclarer le second jeton, de basculer les clients, puis de retirer l'ancien. La montée du provider est une PR à part.

Hôte, port et autorité du cache sortent d'OpenTofu (`cache_host`, `cache_port`, `cache_server_ca_certs`) et se copient dans `gcp/k8s/values/` comme ceux de Cloud SQL. L'hôte est celui du point de terminaison principal : le mode sans cluster n'a pas de point de découverte. L'autorité est celle de l'instance seule. `VerifyCA` retenu. `VerifyFull` est accepté par S31, parce qu'il est plus strict. Il ne sert qu'après lecture des SAN du certificat serveur : `CACHE_HOST` est une IP privée, il faut donc une IP SAN, que la page de Google ne documente pas. S31 refuse `Disable` et toute autre valeur que `VerifyCA` et `VerifyFull`. Le paquet de `cache-ca.pem` contient toutes les autorités que la sortie liste. Échéance : à partir de l'an 4, relire `cache_server_ca_certs` et installer toutes les CA listées, avant l'expiration de l'actuelle, au plus tard 10 ans après sa création (page [Manage in-transit encryption](https://docs.cloud.google.com/memorystore/docs/valkey/manage-in-transit-encryption), relue par the security reviewer le 2026-12-01). Recréer l'instance change son autorité et casse le paquet en place.

### Démontage en deux temps

Trois protections empêchent un `tofu destroy` direct : `deletion_protection` du cluster GKE, `deletion_protection` et `deletion_protection_enabled` de l'instance Cloud SQL, `deletion_protection_enabled` de l'instance Memorystore. Sans démontage, le cluster et les instances restent et facturent (R-15).

Les quatre réglages de ces trois protections lisent une seule variable de la racine principale, `deletion_protection`, vraie par défaut et qui refuse `null`. Aucun fichier du dépôt ne lui donne une autre valeur : S15 refuse un défaut à `false`, un fichier `tfvars`, un `TF_VAR_deletion_protection` ou un `-var deletion_protection` dans un fichier suivi, et une protection écrite `false` ou en dur.

Une personne lance chaque temps, jamais la CI ni un agent, et aucune tâche du dépôt ne les contient. Premier temps : elle passe la variable à `false` depuis son propre terminal, par `TF_VAR_deletion_protection=false` ou par `-var deletion_protection=false`, le temps d'un `tofu apply` de la racine principale, sans rien écrire dans un fichier. Second temps : elle lance `tofu destroy` sur la racine principale, puis sur `gcp/budget/`. La racine `gcp/bootstrap/` ne se détruit pas de cette façon : son bucket et sa clé portent `prevent_destroy`, parce qu'une clé Cloud KMS ne se supprime pas et qu'une clé perdue rend tous les états illisibles. [gcp/README.md](../gcp/README.md) dit ce qu'on en fait.

Le lendemain, elle relit le rapport de facturation filtré sur le projet, parce que les coûts arrivent en retard : c'est ce contrôle qui montre ce qui a survécu. Certaines ressources n'ont pas d'étiquette, donc le filtre par projet les voit et le filtre par étiquette les manque : les activations d'API (`google_project_service`), le réseau, le sous-réseau, et le point de terminaison Private Service Connect que le service crée lui-même, dont l'héritage des étiquettes n'est pas vérifié.

## Sécurité

### Secrets

Les Secrets du cluster local sont en clair dans etcd : kind ne chiffre rien au repos, et leurs valeurs survivent au redémarrage du nœud (R-28, mesures du 2026-11-19). Le kubeconfig du projet donne l'administration du cluster à tout processus du poste qui peut le lire. N'y mettez jamais une valeur réelle, copie d'un secret de GCP ou clé d'un service tiers. Une clé de test d'un service tiers se saisit par l'entrée standard, jamais dans un fichier du dépôt.

Ce qui limite le risque : `task up` tire chaque mot de passe au hasard, 40 caractères alphanumériques de `/dev/urandom`, une fois par environnement neuf. Il passe chaque Secret par un tube vers `kubectl create`, seulement s'il manque, sans valeur dans un fichier, une variable de Task ni un argument. Aucun Secret n'est versionné.

| Secret | Clés | Lu par |
| --- | --- | --- |
| `db-auth` | `username` (`app`), `password` | l'API, par fichiers montés sous `/run/secrets/db-auth` |
| `cache-auth` | `password` | l'API, sous `/run/secrets/cache-auth` ; le conteneur d'initialisation du cache |
| `db-superuser` | `username`, `password` | le conteneur Postgres seulement |
| `idp-admin` | `username` (`temp-admin`), `password` | Keycloak et le Job `idp-setup`, en profil standard ; jamais l'application |
| `idp-db` | `username` (`keycloak`), `password` | Keycloak et son conteneur d'attente de la base, en profil standard ; jamais l'application |
| `mail-ui-auth` | `mp-ui-auth` : `mailpit:<mot de passe>` | Mailpit seulement, profil standard, par `secretKeyRef` ; jamais l'application |

`idp-admin` est le compte d'amorçage de Keycloak, temporaire par conception : Keycloak ne le crée qu'au premier démarrage de sa base. Pour un compte durable, créez un utilisateur administrateur dans la console, puis retirez celui-là. `task app:down` emporte la base de Keycloak avec le volume de Postgres : le `task up` suivant recrée les deux Secrets, le rôle, la base et le compte.

Le Secret `gateway-tls` porte la clé et le certificat auto-signé de l'écouteur HTTPS. `task up` ne le recrée que s'il manque, et prévient, sans s'arrêter, quand le certificat expire dans moins de 30 jours. Pour le changer, supprimez-le dans le namespace `saas-b2b`, avec le kubeconfig et le contexte du projet, puis lancez `task up` : l'HTTPS est coupé le temps de l'opération. Ne l'installez jamais comme autorité de confiance dans le magasin du poste ou du navigateur : un navigateur qui ferait confiance à cette autorité la ferait pour tout le poste.

### Recherche de secrets et scan

Betterleaks 1.10.1 tourne en pre-commit (`tests/tools/betterleaks-hook.sh`) et dans `secrets.yml` sur tout l'historique Git, avec `detect-private-key`. Il ne valide jamais un secret en ligne. Ses exceptions, une par fichier et par règle, sont dans `.betterleaks.toml` ; une version inférieure à 1.10.0 ou une version 2 est refusée (ADR-017 de CELIAN, contrôles S37 et S38). Trivy scanne le HCL (`task gcp:scan`). Le job `scan-images`, dans CELIAN et dans ce projet, scanne les images du profil lite au seuil HIGH. Les images construites par le projet et celles de `gcp` bloquent ; les images tierces du cluster local sont signalées dans le résumé du job sans le faire échouer. La classe de chaque image est dans `security/scan-policy.yaml`, les exceptions datées dans `security/scan-exceptions.yaml`.

Le même job écrit le SBOM CycloneDX de chaque image construite et le garde comme artefact de l'exécution (`sbom-amd64`, `sbom-arm64`).

### Mises à jour

Renovate propose les mises à jour d'une version publiée depuis 7 jours au moins ; un correctif de sécurité passe sans ce délai si sa PR passe toute la matrice. Les images de ghcr.io, quay.io et mcr.microsoft.com n'ont pas de date de publication que Renovate sait lire (ADR-016) : leurs mises à jour attendent que la personne qui maintient le projet coche l'approbation sur le tableau de bord de Renovate, après avoir lu la date de publication amont. Jamais un agent. Les actions et les hooks sont figés par SHA, avec le tag en commentaire.

## Intégration continue

Les workflows du projet généré sont dans `.github/workflows/`.

| Workflow | Rôle |
| --- | --- |
| `checks.yml` | les jobs `check` (`task check`) et `unit` (`task test`), sur chaque PR et sur `main` |
| `e2e.yml` | les jobs `e2e-lite` (`PROFILE=lite task test:e2e` sur kind, 45 minutes au plus, qui finit par `task test:images`), `e2e-standard` (de même avec `PROFILE=standard`, Flux compris) et `scan-images` (E27 sur les images du profil standard, qui contient celles du lite), sur chaque PR et sur `main` |
| `ci.yml` | tous les hooks pre-commit sur tous les fichiers, le validateur de configuration de Renovate, commitlint sur le titre de la PR |
| `secrets.yml` | Betterleaks sur tout l'historique |
| `gcp-plan.yml` | `tofu plan` de `gcp/envs/prod/` sur une PR, en lecture seule, après approbation d'un relecteur de l'environnement GitHub `gcp-plan` ; ne tourne qu'une fois la couche GCP amorcée, et jamais d'apply (voir [gcp/README.md](../gcp/README.md)) |
| `gcp-on-kind.yml` | le job `gcp-on-kind` (E16 : la couche `gcp` sous Config Sync sur un cluster kind, 30 minutes au plus), sur chaque PR et sur `main` ; il fait lire le commit à tester sans identifiant, donc il saute en l'écrivant dans le journal quand le dépôt ne se lit pas sans identifiant, un dépôt privé par exemple ; il n'est pas un contrôle requis du ruleset |
| `release-please.yml` | versions et `CHANGELOG.md`, sur `main` |

Le dépôt porte ses propres conventions Git : Conventional Commits vérifiés par commitlint, hooks pre-commit, Renovate, release-please. Dans une copie autonome du dossier, `pre-commit install` pose les hooks ; dans CELIAN, ce sont ceux de CELIAN qui s'appliquent, et le contrôle X01 exerce ceux-ci dans une copie.

Les cinq jobs `check`, `unit`, `e2e-lite`, `e2e-standard` et `scan-images` ne portent ni `if:` ni `continue-on-error` : chacun tourne à chaque PR et la fait échouer s'il échoue, et le contrôle S32 le vérifie. kind, kubectl, Task, conftest et Trivy viennent de `tests/tools/install.sh`, chacun vérifié contre sa somme SHA-256 de `tests/tools/SHA256SUMS`, sans action tierce ; kind et kubectl ne s'installent que sous Linux amd64, le runner. Aucun workflow ne s'exécute avec `pull_request_target` ni `workflow_run`, aucun ne lance un téléchargement par un tube vers un shell, et seul `release-please.yml` écrit, avec ses trois droits (S17).

Dans CELIAN, le workflow du golden repo lance en plus `envoy-render` et `export`, et ses propres `gcp-on-kind`, `unit`, `e2e-lite`, `e2e-standard` et `scan-images`, qui installent kind par le catalogue de CELIAN. Sur un projet privé, les jobs sur kind créent chacun un cluster à froid à chaque PR et à chaque `push` sur `main`, et consomment des minutes de CI ; ce coût n'est pas encore chiffré.

Les réglages du dépôt ne passent pas par un workflow : un workflow qui les poserait demanderait un secret d'administration dans le dépôt. `scripts/github/apply-settings.sh` les pose, et la personne qui maintient le projet le lance une fois, avec ses droits d'administration, après avoir créé le dépôt et poussé le premier commit (ADR-023 de CELIAN). Il règle la fusion en squash seule, les permissions des workflows en lecture, l'approbation des contributeurs externes et le ruleset de `.github/rulesets/main.json`, qui demande la relecture des propriétaires de `.github/CODEOWNERS`. Chaque contrôle requis porte l'`integration_id` de l'application GitHub Actions (15368, lu sur api.github.com le 2026-12-03), et le script sort en code 3 quand GitHub refuse la lecture des rulesets. Les contrôles requis du ruleset sont `pre-commit`, `secrets (full history)`, `check` et `unit`, avec `e2e-lite`, `e2e-standard` et `scan-images` : un job qui peut sauter ou attendre une personne n'y figure pas. Le ruleset garde `required_approving_review_count` à 0, comme celui de CELIAN : l'effet de la relecture des propriétaires sur un dépôt à une seule personne n'est pas établi, voir l'ADR-023.

## Démonter l'environnement local

`task down` retire le conteneur du miroir, après contrôle de son nom, de son étiquette et de son image, puis supprime le cluster. Il garde le volume du miroir et affiche ce qui reste sur le poste : le volume et sa taille, les images du cache du moteur (nœud, miroir, images de base des constructions) et la commande qui les retire (`docker image rm`). `task app:down` garde le cluster et supprime l'application avec sa base. `task mirror:purge` retire le volume du miroir, et le `task up` suivant demande le réseau.

## Dépannage

Chaque refus de `task up` dit ce qu'il a trouvé et rien n'est créé avant lui. Les messages sont en anglais, comme le code.

| Le message contient | Cause | Remède |
| --- | --- | --- |
| `no container engine found` | la commande `docker` n'est pas dans le `PATH` | installer un moteur de conteneurs qui la fournit |
| `the container engine does not answer` ou `gave no answer` | le moteur est arrêté, ou ne répond pas en 10 s | le démarrer ou le redémarrer, puis relancer `task up` |
| `DOCKER_HOST points docker at` | `DOCKER_HOST` désigne un autre moteur que le socket local | `unset DOCKER_HOST` |
| `DOCKER_CONTEXT selects the docker context` ou `the docker context ... points at` | le contexte courant n'est pas un socket unix local | `unset DOCKER_CONTEXT`, ou `docker context use default` |
| `KIND_EXPERIMENTAL_PROVIDER=...` | kind créerait le cluster avec un autre moteur que docker | `unset KIND_EXPERIMENTAL_PROVIDER` |
| `KIND_EXPERIMENTAL_DOCKER_NETWORK=...` | les nœuds iraient sur un autre réseau que `kind`, où tourne le miroir | `unset KIND_EXPERIMENTAL_DOCKER_NETWORK` |
| `kind is not installed` ou `kind ... found, 0.33.0 expected` | kind absent ou d'une autre version | installer kind 0.33.0 (section « Installer kind ») |
| `kubectl is not installed` ou `kubectl ... found` | kubectl absent ou hors de la plage 1.35 à 1.37 | installer un kubectl de cette plage |
| `Docker Engine ... found, 28.0.0 or later expected on Linux` | un moteur plus ancien laisse le réseau local joindre des ports non publiés | mettre Docker Engine à jour |
| `the container engine declares ... MiB of memory` | la mémoire déclarée est sous le seuil du profil | donner plus de mémoire à la machine virtuelle du moteur, du nombre de Mio que dit le message |
| `host port ... is already in use on 127.0.0.1` | un autre programme tient le port | libérer le port, puis relancer |
| `host port ... cannot be checked` | le bash de la machine n'a pas `/dev/tcp`, ou un filtre coupe 127.0.0.1 | utiliser un bash qui le prend en charge |
| `the cluster saas-b2b exists, but does not publish host port` | le cluster date d'avant ces ports | `task down`, puis `task up` |
| `the volume of the database ... exists without the Secret` | un nouveau mot de passe n'ouvrirait pas les données du volume | retirer ensemble le volume et les Secrets de la base : `task down` retire le cluster, donc les deux |
| `the container saas-b2b-mirror is not the mirror of this project` | un conteneur de ce nom existe sans l'étiquette du projet | il est laissé en place : le retirer ou le renommer soi-même |

Un refus d'un autre ordre, un déploiement qui n'est pas prêt dans son délai par exemple, nomme la commande `kubectl` à lancer, avec le kubeconfig du projet, pour lire les pods ou le journal.

### Déboguer l'API, qui n'a pas de shell

L'image d'exécution de l'API est une image chiseled (ADR-018) : ni shell, ni gestionnaire de paquets, ni ICU, ni fuseaux horaires. `kubectl exec` y échoue. On attache au pod un conteneur éphémère. Il garde le profil `restricted` du namespace (`--profile=restricted`) et partage les processus de l'API (`--target=api`). Son image est celle du cache, que le cluster a déjà tirée par condensat et qui a un shell : aucune image de plus à servir au miroir.

```text
export KUBECONFIG="$HOME/.kube/kind-saas-b2b"
POD="$(kubectl --context kind-saas-b2b --namespace saas-b2b get pod -l app.kubernetes.io/name=api -o name)"
IMAGE="$(kubectl --context kind-saas-b2b --namespace saas-b2b get deployment cache -o jsonpath='{.spec.template.spec.containers[0].image}')"
kubectl --context kind-saas-b2b --namespace saas-b2b debug -it "$POD" --target=api --profile=restricted --image="$IMAGE" -- sh
```

Dans ce shell, `ps` montre l'API en PID 1 et `ls /proc/1/root/app` ses fichiers, sous l'UID 1654 du pod. Essayé le 2026-12-01 sur kind 0.33.0 avec kubectl 1.37.1 : le conteneur éphémère a pris les champs du profil `restricted` (`runAsNonRoot`, capacités retirées, pas d'élévation de privilège, `seccompProfile` `RuntimeDefault`). Sur GKE, le cache est Memorystore : aucun Deployment `cache` ne fournit l'image, et le droit `update` sur `pods/ephemeralcontainers` n'est pas vérifié. L'image de débogage et le droit se tranchent à la GATE 2 ([écart E18-2 de `tasks.md`](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/tasks.md)).

## Pour aller plus loin

La spécification ([`spec.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/spec.md)), le plan et les tâches sont dans le [dossier de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/tree/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b), avec les contrats de commandes ([`contracts/task-cli.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/contracts/task-cli.md)), de couches ([`contracts/layers.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/contracts/layers.md)), de Secrets ([`contracts/secrets.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/contracts/secrets.md)) et d'API ([`contracts/http-api.md` de la spécification 001 de CELIAN](https://github.com/Endikk/CELIAN/blob/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/specs/001-golden-repo-saas-b2b/contracts/http-api.md)). Les décisions sont dans les ADR de CELIAN, [`docs/adr/`](https://github.com/Endikk/CELIAN/tree/5c6f9c08578e21b0308c7bcdd89352c09b49cd71/docs/adr).
