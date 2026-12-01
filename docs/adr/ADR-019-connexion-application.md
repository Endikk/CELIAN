# ADR-019. L'exemple se connecte par un code d'autorisation avec PKCE, le jeton reste en mémoire du navigateur, et l'API refuse tout appel sans jeton valide sauf la santé

| Champ | Valeur |
| --- | --- |
| Statut | proposé, à valider par Lucas à la GATE 2 |
| Date | 2026-12-01 |
| Auteur | [ARCHI] |
| Décideur | Lucas, en attente |
| BENCH lié | [BENCH-017](../benchmarks/BENCH-017-connexion-front.md) |
| Remplace | aucun ; applique l'[ADR-013](ADR-013-fournisseur-identite.md) et ne change aucune de ses décisions |

## Contexte et problème

Keycloak tourne dans le profil standard (royaume `app`, clients `saas-b2b-front` public et `saas-b2b-api`, inscription ouverte), mais le front n'a aucune connexion et l'API ne vérifie aucun jeton : le README du golden le dit à sa ligne « Fournisseur d'identité ». Lucas a décidé le 2026-12-01 de brancher la connexion dans l'exemple avant la phase 3. L'ADR-013 a déjà fixé le contrat de vérification de l'API (section « Vérification des jetons par l'API »), l'existence d'une interface de connexion commune du front avec une implémentation par cible, et le profil lite sans fournisseur (question 1, réponse de Lucas du 2026-11-24). Il n'a pas choisi la bibliothèque du front, ni dit où vit le jeton dans le navigateur, ni quelles routes exigent un jeton, ni ce que fait l'application en lite.

Les contraintes viennent de la constitution (principes I, II, V, VIII, IX) et du PRD (ENF-02 : seule la couche de cible change). La règle de Lucas pour tout code : authentification vérifiée côté serveur, aucun utilisateur ne lit la donnée d'un autre en changeant un identifiant. FR-009 interdisait tout code d'application hors santé, exemple et front : la spec 001 l'amende le même jour (amendement du 2026-12-01). Cet ADR en dit le contenu.

Faits établis par la recherche du jour, relus à la source quand ils sont repris ici (section Sources). Sur `gcp`, la documentation lue d'Identity Platform décrit la connexion par SDK et ne documente ni un point d'autorisation OIDC pour un client tiers ni le PKCE : la bibliothèque du front ne s'applique donc qu'à la cible `local`, et l'implémentation `gcp` suit l'ADR-013. Dans le royaume livré, le client du front exige PKCE S256, refuse l'implicite et le mot de passe direct, et ses URI de redirection sont exactes (`http://localhost:18080/` et `https://localhost:18443/`) ; un mappeur d'audience ajoute `saas-b2b-api` aux jetons d'accès. Le front et Keycloak partagent une origine derrière la gateway (HTTPRoute vers `/realms/` et `/resources/`), si bien que les appels du navigateur vers Keycloak ne sont pas inter-origines.

## Options considérées

Bibliothèque du front sur `local`, grille de [BENCH-017](../benchmarks/BENCH-017-connexion-front.md) :

| Option | Score BENCH (sur 100) | Verdict | Raison principale |
| --- | --- | --- | --- |
| oidc-client-ts 3.5.0 | 73 | retenue | Générique OIDC, Apache-2.0, le lieu du jeton se règle (`userStore`), aucun produit propre à Keycloak dans le code que l'interface commune appelle. Égalité de grille avec keycloak-js, départagée par jugement |
| keycloak-js 26.2.5 | 73 | écartée | Meilleure gouvernance (cinq mainteneurs, projet Keycloak à la CNCF), mais propre à Keycloak : elle ne servirait que la couche `local`. Version non alignée sur le serveur 26.8.2, lieu de stockage du jeton non établi par les sources lues |
| react-oidc-context 3.3.1 | 64 | écartée | Une couche de plus sur oidc-client-ts, aucun test React 19 trouvé alors que le front est en React 19.3.1 |

Où vit le jeton dans le navigateur. Ce n'est pas un choix de bibliothèque, il n'a pas de grille, et la question 1 reste ouverte pour Lucas :

| Voie | Verdict | Raison principale |
| --- | --- | --- |
| Mémoire du navigateur seulement | retenue | Aucune copie persistante lisible après la fermeture de l'onglet ; coût : une reconnexion par redirection à chaque rechargement de page |
| `sessionStorage` (défaut de la bibliothèque) ou `localStorage` | écartée | Toute exécution de script dans la page lit le jeton ; le gain (survivre au rechargement) ne vaut pas ce risque pour un exemple destiné à des données personnelles |
| Serveur relais (BFF) qui tient les jetons | non retenue pour le golden, question 1 | Le brouillon puis la RFC 10017 le recommandent fortement pour les applications d'entreprise, mais il ajoute un composant, un client confidentiel et des Secrets, au-delà de FR-009 et de l'ADR-013 |

## Décision

Le front de l'exemple obtient son jeton par le flux code d'autorisation avec PKCE S256, avec oidc-client-ts, en gardant le jeton en mémoire. L'API de l'exemple vérifie elle-même chaque jeton avec le contrat de l'ADR-013 et exige un jeton sur toutes ses routes, sauf `GET /api/healthz` et `GET /api/readyz`. Les notes appartiennent au `sub` du jeton.

### Front

Une interface commune de connexion, dans le code commun du front : l'état de la session, l'obtention du jeton d'accès, la connexion et la déconnexion. Trois implémentations, chacune dans la couche de cible :

| Implémentation | Couche | Rôle |
| --- | --- | --- |
| `oidc` | `local` | oidc-client-ts contre Keycloak, profil standard |
| `none` | `local` | Profil lite : aucune connexion, bannière visible qui dit que l'authentification est coupée |
| `google` | `gcp` | SDK de Google, persistance en mémoire ; bloquée jusqu'au choix du fournisseur de connexion (T180) |

La couche commune ne connaît ni Keycloak ni Google. Le choix de l'implémentation se fait à la construction de l'image par une variable de cible (`local` ou `gcp`), que la CI et `task up` posent ; l'image `gcp` ne contient donc ni `oidc` ni `none`, ce qu'un contrôle statique vérifie. Les valeurs publiques (mode, émetteur, identifiant du client) viennent de `app-config` : le déploiement les met à disposition du front au démarrage, par un fichier de configuration public que [DEV] et [OPS] fixent à T176 et T177. Rien de secret n'y entre.

Le flux, sur `local` : `response_type=code`, `code_challenge_method=S256`, portée `openid`, le retour sur `/` (URI exacte du client). La bibliothèque rend `disablePKCE` possible : le projet ne le pose jamais (condition 1). Après le retour, `code` et `state` disparaissent de l'adresse. `crypto.subtle` n'existe qu'en contexte sécurisé d'après les notes de la 3.5.0, et `http://localhost` en est un d'après MDN : T178 le vérifie dans un vrai navigateur sur `localhost:18080`.

Le jeton vit en mémoire : `userStore` reçoit `InMemoryWebStorage`, exporté par la bibliothèque. L'état d'interaction pendant la redirection (dont le vérificateur PKCE) reçoit `sessionStorage`, et non le `localStorage` que la bibliothèque prend par défaut. Un rechargement de page perd le jeton : le front relance une connexion par redirection, que la session Keycloak rend sans saisie tant qu'elle dure. Le renouvellement avant l'expiration emploie le jeton de rafraîchissement que la bibliothèque garde en mémoire avec l'utilisateur (`signinSilent` le préfère à l'iframe quand il existe). `api.ts` reste l'unique appelant de `fetch` (contrôle S20) et joint `Authorization: Bearer` ; sur 401, le front relance une connexion une seule fois, sans boucle. La déconnexion supprime la session locale et appelle la fin de session de Keycloak ; la révocation du jeton à la déconnexion (`revokeTokensOnSignout`, faux par défaut) n'est posée que si T168 confirme le point de révocation du royaume.

### Royaume Keycloak

Le client `saas-b2b-front` ne change pas sur PKCE, flux et URI. Le royaume écrit en clair les réglages dont les défauts sont inconnus de cette lecture : durée de vie du jeton d'accès, rotation du jeton de rafraîchissement et réutilisation maximale (réglages du royaume, pas du client), durées de session, et l'URI de déconnexion valide du client. T168 lit les noms exacts et les valeurs par défaut dans la documentation de 26.8.2 ; [SECU] propose les valeurs. L'inscription reste ouverte (ADR-013, question 5) ; aucun utilisateur n'est créé d'avance. Le client `saas-b2b-api` est déclaré public alors qu'il sert seulement d'audience : [SECU] dit s'il se réécrit autrement (question 5).

### API

Un seul code, dans la couche commune, pour les deux cibles. Le paquet est `Microsoft.AspNetCore.Authentication.JwtBearer` pour .NET 10, dont T169 lit la dernière 10.0.x et la date avant épinglage (la page lue ne donne que la 10.0.0 et une date de mise à jour, non une date de publication). Les règles de l'ADR-013 s'appliquent sans changement : `RS256` seulement (par `ValidAlgorithms`, dont le défaut est `null`, c'est-à-dire aucune limite), signature par le `kid`, émetteur égal à la valeur de la cible, audience contenant la valeur de la cible, `exp` futur, `iat` passé, `sub` non vide. Le contrat tient en cinq réglages venus de `app-config`, noms proposés et fixés à T176 :

| Réglage | `local` | `gcp` |
| --- | --- | --- |
| `AUTH_MODE` | `Enforce` (standard) ou `Disabled` (lite seulement) | `Enforce` |
| `AUTH_ISSUER` | URL publique du royaume : `http://localhost:18080/realms/app` | `https://securetoken.google.com/<projectId>` |
| `AUTH_AUDIENCE` | `saas-b2b-api` | identifiant du projet |
| `AUTH_KEYS_URI` | Adresse interne des clés de Keycloak, que T174 relève dans le document de découverte | L'adresse retenue par l'ADR-013 |
| `AUTH_KEYS_FORMAT` | `jwks` | `x509` |

L'API récupère elle-même les clés à `AUTH_KEYS_URI`, dans le format que dit `AUTH_KEYS_FORMAT`, par `IssuerSigningKeyResolver`, que la documentation Microsoft décrit comme le délégué appelé pour trouver la clé de signature. Elle ne passe pas par `Authority` ni par la découverte : Microsoft ne traite pas le cas d'un émetteur public différent de l'adresse de découverte, Keycloak ne dit pas quel `iss` sort sous `hostname-backchannel-dynamic`, et Google ne documente aucune découverte pour ses jetons. Le contrat de l'ADR-013 (quatre valeurs et un format) est tenu tel quel. Le rafraîchissement des clés est borné, la durée minimale entre deux lectures étant fixée par [DEV] et [SECU]. `iat` n'est pas un contrôle de `TokenValidationParameters` d'après ce que cette lecture en a établi : il s'écrit à part et se teste. Une adresse de clés en `http://` est refusée au démarrage, sauf si un réglage réservé à la couche `local` l'admet (`AUTH_KEYS_ALLOW_HTTP`, écart voulu listé au README), parce que Keycloak y parle en HTTP.

Routes. L'autorisation par défaut est un utilisateur authentifié (`FallbackPolicy`, qui ne s'applique qu'aux ressources sans métadonnée d'autorisation, `null` par défaut) ; seules `GET /api/healthz` et `GET /api/readyz` portent l'exception explicite. Une route ajoutée plus tard est donc fermée par défaut. `GET /api/notes`, `POST /api/notes` et `GET /api/notes/{id}` répondent 401 sans jeton valide, en problem details comme le reste de l'API. Le document OpenAPI déclare le schéma porteur et la réponse 401. L'API ne journalise jamais un jeton, ni un message d'erreur de validation qui le contienne.

Propriété. Une note porte le `sub` de son créateur. Lire, lister et créer ne voient que les notes du sujet ; la note d'un autre sujet répond 404, par la base comme par le cache, dont la clé contient le sujet. Le schéma de la base reçoit donc le propriétaire (T175) ; la façon de faire évoluer le schéma d'un environnement déjà créé se lit dans RS-04 par [DEV]. Les rôles et autorisations au-delà de cette appartenance restent hors de la décision.

### Profil lite

Le lite n'a pas de Keycloak (ADR-013, question 1, décision de Lucas du 2026-11-24). Il y fixe `AUTH_MODE: Disabled`. L'API ne vérifie alors aucun jeton, traite chaque appel comme venant d'un sujet fixe, et écrit une ligne d'avertissement au démarrage. Le front charge l'implémentation `none` et affiche une bannière visible. La même valeur de `AUTH_MODE` gouverne le front et l'API, pour qu'ils ne divergent pas. Rien n'affaiblit le standard ni `gcp` :

- le défaut du code est le refus : `AUTH_MODE` absent ou inconnu empêche l'API de démarrer ;
- un contrôle statique ne laisse `Disabled` que dans le rendu lite de la cible `local`, et exige `Enforce` dans la couche commune, dans le rendu standard et dans le rendu `gcp` ;
- la gateway n'écoute qu'en 127.0.0.1 (FR-003), si bien que seule une personne du poste atteint une API sans vérification ;
- l'image `gcp` du front ne contient pas l'implémentation `none` (contrôle statique).

### Ce que le golden repo teste

Chaque contrôle porte un identifiant de la famille `AU`, proposition de [ARCHI] que [QA] confirme dans le plan ; un échec nomme la condition.

Unitaires de l'API, sans cluster : AU10 et AU11, un jeton valide signé par une clé de test, servie en jeu de clés et en certificats ; AU12, refus de `none`, de `HS256`, d'un `iss` voisin, d'une `aud` absente ou étrangère, d'un jeton expiré, d'un `iat` futur, d'un `kid` inconnu après un rafraîchissement borné, d'un `sub` vide ; AU13, clés injoignables : 401, sans détail d'erreur ; AU14, refus de démarrer sur `AUTH_MODE` absent ou inconnu et sur une adresse de clés en `http://` sans le réglage de la couche `local` ; AU15, un test énumère les routes de l'API et vérifie que seules les deux routes de santé répondent sans jeton ; AU16, la note d'un autre sujet répond 404 par la base et par le cache ; AU17, aucun jeton dans les journaux ni dans une réponse d'erreur ; AU18, mode `Disabled` : sujet fixe et avertissement au démarrage.

Unitaires du front : AU20, le jeton accompagne chaque appel de `/api` ; AU21, un 401 relance une seule connexion ; AU22, aucune écriture du jeton dans `localStorage` ni `sessionStorage` (espion sur `Storage`) ; AU23, l'adresse d'autorisation porte `response_type=code` et `code_challenge_method=S256` ; AU24, `code` et `state` retirés de l'adresse après le retour ; AU25, mode `Disabled` donne l'implémentation `none` et sa bannière, un mode inconnu un écran d'erreur.

Statiques : AU30, royaume : client public, PKCE S256, ni implicite ni mot de passe direct, URI exactes sans joker, durées et rotation écrites ; AU31, `AUTH_MODE: Disabled` seulement dans le rendu lite de `local` ; AU32, la couche commune et le rendu `gcp` ne contiennent ni adresse de Keycloak ni adresse de Google propre à une cible hors de leur couche, S06 et S07 étendus, et `none` absent de l'image `gcp` ; AU33, aucune occurrence de `disablePKCE` ni d'un flux implicite dans le front ; AU34, le front est servi avec une politique de contenu qui limite les scripts à l'origine (à lire dans `nginx.conf`, que cette lecture n'a pas ouvert : T174 constate l'état et T177 l'ajoute si elle manque).

Sur kind, profil standard, avec le vrai Keycloak : AU40, un jeton d'un client de test, créé puis supprimé par le test, est accepté ; le même jeton altéré, ou émis sans le mappeur d'audience, est refusé ; AU41, le document de découverte lu par l'URL interne : l'`issuer` annoncé est relevé et comparé à `AUTH_ISSUER`, et l'adresse des clés répond depuis le pod de l'API (point que l'ADR-013 laissait non vérifié) ; AU42, Keycloak refuse une demande d'autorisation sans défi PKCE et avec la méthode `plain` ; AU43, en lite les notes répondent sans jeton, en standard 401.

Sur `gcp`, sans cloud : AU50, le rendu `gcp` de `app-config` porte l'émetteur de Google pour la variable du projet, l'audience égale au projet et l'adresse de clés retenue ; aucun objet Keycloak ; `tofu validate` et conftest comme l'ADR-013.

À la main, D06 : se connecter par le front, recharger, se déconnecter, en standard puis en lite (T178). Un parcours automatisé dans un navigateur sans interface n'est pas dans cette décision : il ajoute un navigateur à la chaîne d'approvisionnement, ce que [SECU] et [QA] pèsent (question 4).

### Conditions

1. PKCE et flux. Le client du front est public, exige S256, n'a ni flux implicite ni mot de passe direct, et n'a que des URI exactes ; le front ne pose jamais `disablePKCE`. Contrôles : AU30, AU33, AU23, AU42.
2. Lieu du jeton. En mémoire seulement ; l'état d'interaction en `sessionStorage` ; l'adresse nettoyée au retour. Contrôles : AU22, AU24.
3. Durées et rotation écrites en clair dans le royaume, sans défaut implicite, valeurs de [SECU]. Contrôle : AU30.
4. Vérification de l'API : les règles de l'ADR-013, sans exception. Contrôles : AU10 à AU14.
5. Fermé par défaut : seules les deux routes de santé sont publiques. Contrôle : AU15.
6. Propriété des notes par le `sub`, base et cache. Contrôle : AU16.
7. Lite : `Disabled` enfermé dans le rendu lite de `local`, refus par défaut, avertissement, bannière. Contrôles : AU14, AU18, AU25, AU31, AU43.
8. Clés : HTTPS exigé hors couche `local`, rafraîchissement borné, refus quand elles manquent. Contrôles : AU13, AU14.
9. Aucun jeton dans les journaux ni dans les erreurs. Contrôle : AU17.
10. Politique de contenu du front qui limite les scripts à l'origine, parce que le jeton en mémoire ne protège pas d'un script injecté. Contrôle : AU34.
11. Couche commune neutre : aucune adresse ni SDK propre à une cible. Contrôles : AU32, AU50.
12. Parité d'interface : les trois implémentations passent les mêmes tests de l'interface commune (AU20 à AU25 avec chaque implémentation simulée), `gcp` compris dès qu'elle existe.

### Portée

La décision couvre le front et l'API de l'exemple sur `local` (profils lite et standard) et la cible `gcp` décrite en code. Hors de la décision : l'implémentation `google` du front tant que le fournisseur de connexion n'est pas choisi ; la gestion des utilisateurs d'un client réel ; les rôles ; un serveur relais ; l'envoi de mails par Keycloak (ADR-014) ; l'on-prem. La spec ne nomme aucun produit : elle déclare `identity` (ADR-013) et l'amendement de FR-009 parle de jeton et de connexion.

## Conséquences

### Positives

- L'exemple n'est plus une API ouverte : un appel sans jeton valide répond 401, une note d'un autre sujet répond 404, et une route ajoutée plus tard est fermée par défaut.
- Le jeton n'est écrit dans aucun stockage du navigateur : un script qui lit `localStorage` ou `sessionStorage` n'y trouve rien (limite : il lit encore la mémoire de la page si un script s'y exécute, d'où la condition 10).
- Le contrat de vérification est testé sans cluster sur les deux formats de clés, puis contre le vrai Keycloak ; le point laissé non vérifié par l'ADR-013 (chemin interne, `issuer` annoncé) devient un test, AU41.
- La règle de RS-25 (aucun déploiement réel sur GCP sans authentification) devient tenable à la livraison du parcours `gcp`.
- Le profil lite garde son poids sans Keycloak, avec une API sans vérification que quatre barrières enferment dans le rendu lite du PC.

### Négatives

- Le front en mémoire redemande une connexion par redirection à chaque rechargement ; l'expérience est moins fluide que celle d'un jeton persistant.
- Le jeton d'accès et celui de rafraîchissement restent lisibles par un script exécuté dans la page. Le brouillon de la RFC 10017 (6.3) décrit ce modèle comme le plus exposé des trois, et recommande le serveur relais pour les applications d'entreprise (6.1.4.3). La rotation du jeton de rafraîchissement et des durées courtes (condition 3), la politique de contenu (condition 10) et le stockage en mémoire réduisent le risque sans le supprimer. À proposer au DSI comme risque durable.
- oidc-client-ts n'a pas de fondation : écart au principe V justifié par le BENCH-017 (fonctionnalité non comparable) ; aucun nombre de mainteneurs actifs trouvé.
- Le profil lite expose une API sans authentification à tout processus du poste ; l'avertissement et la bannière le disent, FR-003 en limite la portée.
- Deux implémentations à écrire et à tester de plus que prévu (`none` et `google`), et un champ propriétaire dans la base de l'exemple, hors du FR-009 d'origine.
- Un parcours automatique dans un navigateur manque : la connexion réelle ne se prouve qu'à la main (D06) et par les contrôles AU40 à AU42, qui ne passent pas par le navigateur.
- Le comportement de `crypto.subtle` en `http://localhost` n'est établi que par la règle des contextes sécurisés (MDN) et les notes de la bibliothèque, pas par un essai ; T178.

### Effet sur les cibles hors MVP

La porte reste ouverte. L'API ne dépend que d'un émetteur, d'une audience et de clés dans un format, et le front d'une interface : une cible AWS ou Azure fournirait ses valeurs et son implémentation de connexion. oidc-client-ts s'emploierait telle quelle face à un fournisseur qui parle OIDC.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | Contrôles AU10 à AU50 ; le parcours réel dans un navigateur se fait à la main (D06) et la combinaison `gcp` reste en `pending` du catalogue jusqu'à son essai (ADR-013) |
| II. Spec abstraite, catalogue concret | respecté | La spec parle de connexion et de jeton ; Keycloak et le SDK de Google restent dans leurs couches, AU32 le contrôle |
| III. L'entretien choisit le mode d'hébergement, open source ailleurs | respecté | Sur `local`, bibliothèque open source gratuite ; rien de managé ajouté sur `gcp` |
| IV. Catalogue traçable | sans objet | Une dépendance npm n'est pas une brique du catalogue ; elle se fige par `package-lock.json` |
| V. Gouvernance ouverte d'abord | respecté sous justification | oidc-client-ts n'a pas de fondation ; le BENCH-017 justifie par la portabilité (fonctionnalité non comparable) ; question 2 pour Lucas |
| VI. Récent mais éprouvé | respecté | Apache-2.0, release du 2026-03-13 (moins de 12 mois), aucun avis publié ; mises à jour après 7 jours |
| VII. Une commande pour démarrer | respecté | Aucune étape manuelle de plus : `task up` construit l'image de la cible et le royaume s'importe au démarrage |
| VIII. Aucun fait de mémoire | respecté | Faits relus à la source le 2026-12-01 ; signalés comme non vérifiés : version 10.0.x de JwtBearer, noms et défauts du royaume, `nginx.conf`, `crypto.subtle` en HTTP sur `localhost`, SDK de Google |
| IX. Aucun secret dans le dépôt | respecté | Client public, aucun secret dans le front ni dans `app-config` ; la clé de Google (ADR-013) reste publique et restreinte |
| X. Aucune dépense cloud sans accord | respecté | Rien ne se crée sur GCP ; l'implémentation `gcp` se teste avec un SDK simulé |

### Dérogations

Aucune.

## Condition de révision

- La décision se rouvre si la lecture du code de keycloak-js montre un stockage en mémoire réglable : l'égalité de la grille se rompt alors en sa faveur (BENCH-017, section 7), et la question 2 revient à Lucas.
- Elle se rouvre vers un serveur relais si [SECU] ou Lucas jugent le jeton en mémoire insuffisant pour des données personnelles réelles (question 1).
- Elle se rouvre si oidc-client-ts reste sans release 12 mois (dernière : 2026-03-13), passe en maintenance ou en archive, ou publie un avis non corrigé.
- Elle se rouvre si T178 montre que `crypto.subtle` manque en `http://localhost`.
- Le premier déploiement réel sur `gcp` vérifie le parcours du SDK de Google et le refus d'un jeton d'un autre projet (ADR-013, condition 8 et question de la section « Ce que le golden repo teste ») ; un échec rouvre l'implémentation `gcp`.

### Questions ouvertes

1. Jeton en mémoire dans le navigateur ou serveur relais, pour Lucas et [SECU]. La RFC 10017 (6.1.4.3, via la page de l'éditeur) recommande fortement le serveur relais pour une application d'entreprise, et décrit le client sans serveur comme le plus exposé (6.3). Avis de [ARCHI] : le jeton en mémoire pour le golden, parce que l'ADR-013 a déjà placé la connexion dans le front et que le serveur relais ajoute un composant et un client confidentiel ; le serveur relais fait l'objet d'un ADR si [SECU] le demande avant la GATE 2.
2. Départage de l'égalité du BENCH-017, pour Lucas. Avis de [ARCHI] : oidc-client-ts, pour le lieu du jeton réglable et la portabilité de l'interface ; keycloak-js passe devant si [SECU] établit à la source qu'il garde le jeton en mémoire de façon réglable.
3. Valeurs des durées et de la rotation du royaume, pour [SECU], après la lecture de T168.
4. Parcours dans un navigateur sans interface en CI, pour [QA] et [SECU] : le coût est un navigateur de plus à figer par condensat (FR-008) et à scanner (FR-021). Avis de [ARCHI] : D06 à la main pour la GATE 2, le navigateur automatique après.
5. Client `saas-b2b-api` du royaume, pour [SECU] : déclaré public alors qu'il n'émet rien. À réécrire ou à laisser, selon la documentation de 26.8.2.
6. Fournisseur de connexion de l'exemple sur `gcp`, pour [PO] et [DEV] (déjà ouverte par l'ADR-013) : T180 attend ce choix.

## Sources

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| [BENCH-017](../benchmarks/BENCH-017-connexion-front.md), sections 5 et 9 | 2026-12-01 | Réglages de oidc-client-ts (`userStore`, `stateStore`, `disablePKCE`, flux code seul), licences, release, avis, tailles |
| [ADR-013](ADR-013-fournisseur-identite.md) | 2026-12-01 | Contrat de vérification, interface commune, profil lite sans fournisseur, parcours `gcp` par le SDK de Google |
| <https://learn.microsoft.com/en-us/dotnet/api/microsoft.identitymodel.tokens.tokenvalidationparameters.validalgorithms> | 2026-12-01 | `ValidAlgorithms` : seuls les algorithmes listés sont valides si la collection n'est pas vide ; défaut `null` |
| <https://learn.microsoft.com/en-us/dotnet/api/microsoft.identitymodel.tokens.tokenvalidationparameters.issuersigningkeyresolver> | 2026-12-01 | `IssuerSigningKeyResolver` : délégué appelé pour retrouver la clé de signature |
| <https://learn.microsoft.com/en-us/dotnet/api/microsoft.aspnetcore.authorization.authorizationoptions.fallbackpolicy> | 2026-12-01 | `FallbackPolicy` ne s'applique que sans métadonnée d'autorisation ; `null` par défaut |
| <https://learn.microsoft.com/en-us/aspnet/core/security/authentication/configure-jwt-bearer-authentication> | 2026-12-01 (par la recherche du jour) | Contrôles attendus d'un jeton, options `MetadataAddress`, `ValidIssuers`, `ValidAudiences` ; ne traite pas le cas d'un émetteur public différent de l'adresse de découverte |
| <https://firebase.google.com/docs/auth/web/auth-state-persistence> | 2026-12-01 | Persistance `local` par défaut dans le navigateur, `inMemoryPersistence` et `setPersistence` ; la page ne parle pas d'Identity Platform |
| <https://www.rfc-editor.org/rfc/rfc10017.html> | 2026-12-01 | RFC 10017, « OAuth 2.0 for Browser-Based Applications », août 2026 d'après la page elle-même ; 6.1.4.3 serveur relais recommandé pour les applications d'entreprise ; 6.2 serveur médiateur de jetons moins sûr ; 6.3 client sans serveur ; 6.3.2.3 rotation ou contrainte du jeton de rafraîchissement. Seule la moitié de la page a été lue ; la section 8 (stockage en mémoire ou persistant) n'a pas été lue |
| <https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts> | 2026-12-01 | `http://localhost` est un contexte sécurisé |
| <https://github.com/authts/oidc-client-ts/releases> | 2026-12-01 | Notes de la 3.5.0 : `crypto.subtle` seulement en contexte sécurisé |
| `CELIAN-recherche/2026-12-01/login/` (hors dépôt) | 2026-12-01 | Recherches du jour : royaume (code de Keycloak 26.8.2 : PKCE imposé par l'attribut, rotation réglage du royaume, mappeur d'audience), ASP.NET, Identity Platform, sécurité des jetons dans un SPA. Les faits repris ici sont ceux relus plus haut ; les autres sont signalés comme non vérifiés |
