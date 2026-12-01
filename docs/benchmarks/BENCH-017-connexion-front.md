# BENCH-017. Bibliothèque de connexion du front

| Champ | Valeur |
| --- | --- |
| Identifiant | BENCH-017 |
| Sujet | Bibliothèque OIDC du front React de l'exemple, parité entre Keycloak sur le PC et Identity Platform sur GCP |
| Statut | brouillon |
| Ouvert le | 2026-12-01 |
| Mis à jour le | 2026-12-01 |
| Auteur | [ARCHI], sur demande du DSI (décision de Lucas du 2026-12-01) |
| Relecteurs | [BENCH] pour la grille, [SECU] pour les licences, les avis et le stockage du jeton |
| Périmètre | Projet généré sur PC (cluster local) et projet généré sur GCP |
| Choix du PRD | Aucune ligne du tableau des choix ouverts : suite d'[ADR-013](../adr/ADR-013-fournisseur-identite.md), qui laisse au front une interface de connexion commune et une implémentation par cible |
| ADR lié | [ADR-019](../adr/ADR-019-connexion-application.md) |
| Verdict proposé | oidc-client-ts, 73 sur 100, à égalité avec keycloak-js (73) ; react-oidc-context 64. Égalité départagée par jugement, section 7 |

## 1. Contexte

[ARCHI] Question : quelle bibliothèque le front de l'exemple emploie-t-il pour obtenir un jeton par le flux code d'autorisation avec PKCE, sur la cible `local` où Keycloak tourne, sans qu'elle ferme la porte à un autre fournisseur plus tard.

[ARCHI] Ce qui en dépend. ADR-013 : l'interface de connexion est commune, l'implémentation vit dans la couche de cible, et sur `gcp` le front passe par le SDK de Google, pas par un flux OIDC (BENCH-012, section 2). Principe II : aucun produit propre à une cible hors de sa couche. Principe V : fondation d'abord. Principe VI : récent mais éprouvé. FR-009 est amendé pour le permettre (spec 001, amendement du 2026-12-01).

[ARCHI] Parité. Sur `local`, la bibliothèque parle à Keycloak (client public `saas-b2b-front`, PKCE S256 imposé par le royaume). Sur `gcp`, aucune source lue ne documente qu'Identity Platform serve d'émetteur à un client OIDC tiers avec PKCE (section 9, S12). La parité demandée est donc une parité d'interface (obtenir un jeton, le joindre aux appels, se déconnecter), pas une parité de bibliothèque : la bibliothèque retenue n'a pas à tourner sur `gcp`, mais ne doit pas rendre l'interface impossible à implémenter ailleurs.

[ARCHI] Hors champ : le choix entre un front qui tient le jeton et un serveur relais (BFF), traité comme question ouverte dans l'ADR-019 ; le fournisseur de connexion de l'exemple sur `gcp` ; la gestion des utilisateurs.

## 2. Options étudiées

| Option | En une phrase | Version examinée | Publiée le | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | Bibliothèque OIDC et OAuth 2.0 générique, sans dépendance à React, une dépendance d'exécution (`jwt-decode`) | 3.5.0 | 2026-03-13 | S1 à S8 |
| react-oidc-context | Fournisseur et hooks React posés sur oidc-client-ts, même organisation | 3.3.1 | 2026-03-13 (relevé de la recherche du jour, non relu sur la page des releases) | S9, S10 |
| keycloak-js | Adaptateur officiel du projet Keycloak, sans dépendance d'exécution | 26.2.5 | 2026-10-27 | S11 à S13 |

[ARCHI] Options repérées mais non étudiées : un code d'autorisation écrit à la main avec `fetch` et `crypto.subtle` (écarté d'emblée : cryptographie et validation d'état à maintenir soi-même, contraire au principe VI) ; une bibliothèque propre à chaque cloud, qui ne se justifie que dans une couche de cible (le SDK de Google sur `gcp`, déjà décidé par l'ADR-013) ; les adaptateurs fournis par des produits SaaS de connexion, hors sujet pour un fournisseur auto-hébergé.

## 3. Critères éliminatoires

[ARCHI] Seuil de release : 2025-12-01, douze mois avant la vérification.

| Option | Licence open source | Ni archivé ni en maintenance | Release de moins de 12 mois | Vérifié le | Résultat |
| --- | --- | --- | --- | --- | --- |
| oidc-client-ts | Oui, Apache-2.0 [S6] | Oui, aucun archivage ni passage en maintenance relevé ; dernier push le 2026-09-01 d'après la recherche du jour | Oui, 3.5.0 le 2026-03-13 [S5] | 2026-12-01 | Retenue |
| react-oidc-context | Oui, MIT [S9] | Oui, aucun archivage relevé ; dernier push le 2026-06-12 d'après la recherche du jour | Oui, 3.3.1 le 2026-03-13 (recherche du jour) | 2026-12-01 | Retenue |
| keycloak-js | Oui, Apache-2.0 [S11] | Oui, dépôt non archivé d'après la recherche du jour | Oui, 26.2.5 le 2026-10-27 [S12] | 2026-12-01 | Retenue |

[ARCHI] Options éliminées : aucune. Les dates de dernier push et d'archivage viennent de la recherche du jour (`CELIAN-recherche/2026-12-01/login/front-oidc-libs.md`, lue par `gh api`) ; je ne les ai pas relues à la source, et [BENCH] le fait avant de passer le statut à « relu ».

## 4. Mesures

[ARCHI] Aucune mesure n'a tourné pour ce rapport. Les critères qu'une mesure alimenterait (taille du paquet livré au navigateur, temps d'un parcours) n'ont pas de source officielle : seules les tailles `unpackedSize` du registre npm sont lues (S6, S10, S13), et elles comptent des fichiers qui ne partent pas dans le navigateur. La mesure utile est la taille gzip du paquet de production du front avec chaque option, relevée par `vite build` ; elle devient la tâche T170 de la spec 001, et le critère d'empreinte (5.6) se note en attendant sur ce que la source établit.

## 5. Notation par critère

Chaque option reçoit une note entière de 0 à 5 ; les points valent note × poids / 5, avec les poids du brief (section 8). Aucun essai de code n'a été fait pour ce rapport : les notes s'appuient sur la lecture des sources, et celles de jugement le disent.

### 5.1 Licence et liberté d'usage, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 5/5 | 15 | Apache-2.0, la licence du générateur | [S6] |
| react-oidc-context | 5/5 | 15 | MIT, compatible Apache-2.0 | [S9] |
| keycloak-js | 5/5 | 15 | Apache-2.0 | [S11] |

### 5.2 Gouvernance (fondation, multi-vendeurs), poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 2/5 | 6 | Organisation `authts`, sans fondation. Nombre de mainteneurs actifs : non trouvé. Réserve qui demande une action : suivre le dépôt à chaque vérification du catalogue | [S5], recherche du jour |
| react-oidc-context | 2/5 | 6 | Même organisation, même absence de fondation, et une dépendance de plus sur oidc-client-ts | [S9], recherche du jour |
| keycloak-js | 4/5 | 12 | Cinq mainteneurs nommés dans `MAINTAINERS.md`, sans affiliation écrite ; le projet Keycloak est à la CNCF, au niveau Incubating d'après BENCH-012. Réserve : la fondation porte Keycloak, la gouvernance propre à ce dépôt renvoie au dépôt du serveur | [S11], [S13], BENCH-012 (S3, S5) |

### 5.3 Maturité et adoption, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 3/5 | 9 | Ligne 3 installée, PKCE et rafraîchissement par jeton documentés dans le README. Aucune liste d'adoptants trouvée. Réserve qui demande une action : l'essai du parcours réel est la tâche T178 | [S5], [S7] |
| react-oidc-context | 2/5 | 6 | Pairs React `>=16.14.0` sans plafond, mais le dépôt développe et teste en React 18.3.1, et le front du golden est en React 19.3.1 : aucun test React 19 trouvé | [S9], recherche du jour |
| keycloak-js | 3/5 | 9 | Adaptateur recommandé par la documentation de Keycloak. Réserve qui demande une action : la version publiée (26.2.5) ne suit pas le serveur épinglé (26.8.2) et le lien entre les deux n'est pas documenté dans les sources lues | [S11], [S12], recherche du jour |

### 5.4 Activité et maintenance, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 3/5 | 6 | Dernière release le 2026-03-13, à huit mois et demi du jour de lecture, dernier push le 2026-09-01. Reste sous le seuil de douze mois | [S5], recherche du jour |
| react-oidc-context | 2/5 | 4 | Même date de release, dernier push le 2026-06-12, plus ancien | recherche du jour |
| keycloak-js | 4/5 | 8 | Six versions listées de la 26.2.0 à la 26.2.5, la dernière le 2026-10-27 ; la page n'affiche pas les années, lues par l'ordre de la liste | [S12] |

### 5.5 Sécurité (CVE, réactivité), poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 4/5 | 8 | Aucun avis publié sur le dépôt. Flux code seulement, l'implicite est refusé ; l'en-tête S256 est posé quand un défi existe, mais le réglage `disablePKCE` existe : il faut un contrôle qui garantit qu'il n'est jamais posé. Le lieu du jeton se choisit : `userStore` est `sessionStorage` par défaut, et `InMemoryWebStorage` est exporté. Pour l'état d'interaction, le défaut est `localStorage` | [S1] à [S4], [S7], [S8], [S14] |
| react-oidc-context | 3/5 | 6 | Mêmes propriétés par la bibliothèque dessous, mais la page des avis de ce dépôt n'a pas été lue | S9 |
| keycloak-js | 3/5 | 6 | Aucun avis publié sur le dépôt, S256 par défaut et erreur sur toute autre méthode d'après la recherche du jour. Le lieu de stockage du jeton n'est établi par aucune source lue : la réserve demande une action | [S11], [S15], recherche du jour |

### 5.6 Empreinte sur PC (RAM, CPU, démarrage), poids 10

[ARCHI] La bibliothèque tourne dans le navigateur : aucune mémoire ni aucun CPU en plus dans le cluster, et le seul coût de l'image du front est le paquet de production. Les trois options reçoivent la même note, faute de mesure (section 4) ; T170 la remplace.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 4/5 | 8 | Rien dans le cluster ; taille livrée non mesurée | S6 |
| react-oidc-context | 4/5 | 8 | Idem, plus un fournisseur React de 117 869 octets décompressés | S10 |
| keycloak-js | 4/5 | 8 | Idem, 143 274 octets décompressés, sans dépendance | S13 |

### 5.7 Portabilité multi-cloud, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 4/5 | 8 | Client générique OIDC et OAuth 2.0. Sur `gcp`, aucune source ne documente Identity Platform comme émetteur d'un tel client : le SDK de Google reste la voie (ADR-013). La bibliothèque resterait employable sur une cible dont le fournisseur parle OIDC | [S7], ADR-013, recherche du jour |
| react-oidc-context | 4/5 | 8 | Même portée, par oidc-client-ts | [S9] |
| keycloak-js | 2/5 | 4 | Conçu pour Keycloak seul (configuration `url`, `realm`, `clientId`) : n'a de sens que dans la couche `local`, et ne se réutilise sur aucune autre cible | [S11], recherche du jour |

### 5.8 Expérience dev et documentation, poids 10

[ARCHI] Notes de jugement, sans essai de code (section 5).

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 4/5 | 8 | Réglages commentés dans le code, un dossier de documentation par flux. Un fournisseur React de quelques dizaines de lignes est à écrire, ce que l'interface commune demande de toute façon | [S1], [S7] |
| react-oidc-context | 3/5 | 6 | Fournit le fournisseur et les hooks, mais impose son modèle de composant, et son comportement en React 19 est à découvrir | [S9] |
| keycloak-js | 3/5 | 6 | Guide officiel du projet, installation par npm recommandée. Pas de couche React officielle trouvée ; la désynchronisation de version est à lever | [S15] |

### 5.9 Coût, poids 5

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| oidc-client-ts | 5/5 | 5 | Gratuit, aucun service | S6 |
| react-oidc-context | 5/5 | 5 | Idem | S9 |
| keycloak-js | 5/5 | 5 | Idem | S11 |

## 6. Grille pondérée

| Critère | Poids | oidc-client-ts | react-oidc-context | keycloak-js |
| --- | --- | --- | --- | --- |
| Critères éliminatoires (section 3) | éliminatoire | passe | passe | passe |
| Licence et liberté d'usage | 15 | 5/5, 15 pts | 5/5, 15 pts | 5/5, 15 pts |
| Gouvernance (fondation, multi-vendeurs) | 15 | 2/5, 6 pts | 2/5, 6 pts | 4/5, 12 pts |
| Maturité et adoption | 15 | 3/5, 9 pts | 2/5, 6 pts | 3/5, 9 pts |
| Activité et maintenance | 10 | 3/5, 6 pts | 2/5, 4 pts | 4/5, 8 pts |
| Sécurité (CVE, réactivité) | 10 | 4/5, 8 pts | 3/5, 6 pts | 3/5, 6 pts |
| Empreinte sur PC | 10 | 4/5, 8 pts | 4/5, 8 pts | 4/5, 8 pts |
| Portabilité multi-cloud | 10 | 4/5, 8 pts | 4/5, 8 pts | 2/5, 4 pts |
| Expérience dev et documentation | 10 | 4/5, 8 pts | 3/5, 6 pts | 3/5, 6 pts |
| Coût | 5 | 5/5, 5 pts | 5/5, 5 pts | 5/5, 5 pts |
| Total | 100 | 73 / 100 | 64 / 100 | 73 / 100 |

## 7. Verdict proposé

[ARCHI] oidc-client-ts, 73 sur 100, à égalité avec keycloak-js, 9 points devant react-oidc-context (64). Le gabarit ne prévoit pas de règle d'égalité : le départage qui suit est un jugement, que Lucas peut renverser.

[ARCHI] Pourquoi oidc-client-ts. Keycloak-js gagne en gouvernance (12 contre 6 points) et en activité, et perd en portabilité (4 contre 8). Deux faits sourcés font pencher vers oidc-client-ts. D'abord, il rend le lieu du jeton réglable et vérifiable : `userStore` accepte `InMemoryWebStorage` (S1, S3), et l'ADR-019 veut le jeton en mémoire seulement ; aucune source lue ne dit où keycloak-js garde le sien. Ensuite, l'interface commune de l'ADR-013 doit survivre à un changement de cible : une bibliothèque propre à Keycloak ne servirait que la couche `local`, et le front porterait deux bibliothèques de connexion dont aucune ne se partage. Ces deux faits ont déjà pesé dans les notes de sécurité et de portabilité : le départage les compte une seconde fois, ce que la lecture doit savoir.

[ARCHI] Sensibilité. Un seul cran suffit à rompre l'égalité : un cran de gouvernance pour oidc-client-ts (+3 points) le place devant, un cran de sécurité pour keycloak-js (+2) place celui-ci devant. Le verdict repose donc sur la note de sécurité de keycloak-js. Si la lecture du code de keycloak-js montre que le jeton reste en mémoire et que ce lieu se règle, sa note passe de 3 à 4, et keycloak-js devance oidc-client-ts de 2 points : il ne reste alors que la portabilité pour défendre oidc-client-ts. [SECU] lit ce point à la source avant « relu ».

[ARCHI] Gouvernance. oidc-client-ts n'a pas de fondation, ce que le principe V demande de justifier. La justification : la fonctionnalité n'est pas comparable, puisque keycloak-js ne sert qu'un fournisseur et que l'interface commune doit en admettre plusieurs ; et aucune bibliothèque OIDC générique portée par une fondation n'a été repérée dans cette lecture, sans que la recherche ait été exhaustive. Un projet à éditeur unique n'est pas en cause ici : l'organisation `authts` regroupe des contributeurs sans société identifiée dans les sources lues.

[ARCHI] Réserves. Le PKCE de oidc-client-ts est actif par défaut et se coupe par `disablePKCE` (S4, S14) : l'ADR-019 exige un contrôle statique et un test sur l'adresse d'autorisation. `crypto.subtle` n'existe qu'en contexte sécurisé d'après les notes de la 3.5.0 (S5) ; `http://localhost` est un contexte sécurisé (S16), ce que T178 vérifie sur le front servi en HTTP sur `localhost:18080`. La date de prochaine vérification : celle de BENCH-012, 2027-05-23.

[ARCHI] Suites. ADR-019. Aucune entrée de `catalog/` : une dépendance npm du golden repo n'est pas une brique du catalogue, elle se fige par `package-lock.json` et Renovate la suit après sept jours (principe VI). Risque à proposer au DSI : R-37 de l'ADR-013 (parcours de connexion différent entre le PC et GCP) est inchangé, et la question du jeton gardé par le navigateur (RFC 10017, ADR-019 question 1) s'ajoute.

## 8. Limites et biais

| Limite | Effet possible sur le verdict | Ce qui la lèverait |
| --- | --- | --- |
| Aucune mesure ni aucun essai de code | Les notes d'empreinte et d'expérience dev sont des jugements | T170 (taille gzip) et T178 (parcours réel contre Keycloak) |
| Faits sur react-oidc-context, les dates de push et le statut CNCF repris de la recherche du jour, non relus à la source | Une note de gouvernance ou d'activité peut bouger d'un cran | Relecture de [BENCH] avant « relu » |
| Années non affichées sur les pages de releases | La cadence de keycloak-js se lit par l'ordre de la liste | Lecture de l'API GitHub avec `gh` |
| Statut de oidc-client-ts et de react-oidc-context : aucun nombre de mainteneurs actifs | La gouvernance de 2/5 est une borne basse prudente | Lecture de l'historique des fusions |
| Auteur du rapport : [ARCHI], pas [BENCH] | Les notes n'ont pas la relecture croisée habituelle | Relecture de [BENCH] et de [SECU] |

## 9. Sources

| ID | URL | Lue le | Ce que la source établit | Officielle |
| --- | --- | --- | --- | --- |
| S1 | <https://raw.githubusercontent.com/authts/oidc-client-ts/main/src/UserManagerSettings.ts> | 2026-12-01 | `userStore` : `window.sessionStorage` par défaut, `InMemoryWebStorage` s'il n'y a pas de fenêtre, exemple `WebStorageStateStore` avec `localStorage` ; `automaticSilentRenew` vaut `true` et commence une minute avant l'expiration ; `revokeTokensOnSignout` vaut `false` | Oui |
| S2 | <https://raw.githubusercontent.com/authts/oidc-client-ts/main/src/OidcClientSettings.ts> | 2026-12-01 | `stateStore` : `window.localStorage` par défaut ; `response_type` vaut `code` ; `scope` vaut `openid` | Oui |
| S3 | <https://raw.githubusercontent.com/authts/oidc-client-ts/main/src/index.ts> | 2026-12-01 | `InMemoryWebStorage` et `WebStorageStateStore` sont exportés | Oui |
| S4 | <https://raw.githubusercontent.com/authts/oidc-client-ts/main/src/SigninRequest.ts> et `OidcClient.ts` | 2026-12-01 | `code_challenge_method` posé à `S256` quand un défi existe ; une erreur « Only the Authorization Code flow (with PKCE) is supported » si `response_type` n'est pas `code` ; `disablePKCE` existe dans les réglages | Oui |
| S5 | <https://github.com/authts/oidc-client-ts/releases> | 2026-12-01 | v3.5.0 publiée le 13 mars ; notes : `crypto.subtle` du navigateur, « available only in secure contexts (HTTPS) » | Oui |
| S6 | <https://registry.npmjs.org/oidc-client-ts/latest> | 2026-12-01 | Version 3.5.0, Apache-2.0, dépendance `jwt-decode` ^4.0.0, `unpackedSize` 1 731 915 octets | Oui |
| S7 | <https://raw.githubusercontent.com/authts/oidc-client-ts/main/README.md> | 2026-12-01 | Flux pris en charge : code avec PKCE, jeton de rafraîchissement ; « the implicit grant is not supported » ; aucun mot sur le stockage ni sur la sécurité du jeton | Oui |
| S8 | <https://raw.githubusercontent.com/authts/oidc-client-ts/main/src/UserManager.ts> | 2026-12-01 | `signinSilent` utilise le jeton de rafraîchissement quand l'utilisateur en a un, sauf `forceIframeAuth` ; signatures de `removeUser` et `signoutRedirect` | Oui |
| S9 | <https://registry.npmjs.org/react-oidc-context/latest> | 2026-12-01 | Version 3.3.1, MIT, pairs `react` >=16.14.0 et `oidc-client-ts` ^3.1.0, développement en React ^18.3.1 | Oui |
| S10 | même page | 2026-12-01 | `unpackedSize` 117 869 octets, aucune dépendance d'exécution | Oui |
| S11 | <https://raw.githubusercontent.com/keycloak/keycloak-js/main/MAINTAINERS.md> | 2026-12-01 | Cinq mainteneurs nommés, sans affiliation écrite | Oui |
| S12 | <https://github.com/keycloak/keycloak-js/releases> | 2026-12-01 | 26.2.5 le 27 octobre, puis 26.2.4, 26.2.3, 26.2.2, 26.2.1, 26.2.0 ; années non affichées | Oui |
| S13 | <https://registry.npmjs.org/keycloak-js/latest> | 2026-12-01 | Version 26.2.5, Apache-2.0, aucune dépendance d'exécution, `unpackedSize` 143 274 octets | Oui |
| S14 | <https://github.com/authts/oidc-client-ts/security/advisories> | 2026-12-01 | « There aren't any published security advisories. » | Oui |
| S15 | <https://github.com/keycloak/keycloak-js/security/advisories> | 2026-12-01 | « There aren't any published security advisories. » ; le guide du projet est <https://www.keycloak.org/securing-apps/javascript-adapter> (lu par la recherche du jour, non relu) | Oui |
| S16 | <https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts> | 2026-12-01 | `http://localhost` est un contexte sécurisé ; la page ne cite pas `crypto.subtle` | Oui |

[ARCHI] Repris de la recherche du jour sans relecture à la source : `CELIAN-recherche/2026-12-01/login/front-oidc-libs.md` (hors dépôt) pour les dates de push, le test React 19 absent de react-oidc-context, la clé `pkceMethod` de keycloak-js et la mention CNCF du README du serveur. Aucune source lue ne documente Identity Platform comme émetteur OIDC d'un client tiers : la page lue par la recherche du jour (<https://docs.cloud.google.com/identity-platform/docs/web/oidc>) décrit la connexion par SDK, sans PKCE.

## 10. Relectures

| Relecteur | Porte sur | Date | Avis |
| --- | --- | --- | --- |
| [BENCH] | Grille, faits repris de la recherche, années des releases | en attente | à rendre |
| [SECU] | Licences, avis, lieu du jeton, `disablePKCE` | en attente | à rendre |
