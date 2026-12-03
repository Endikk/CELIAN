# R5 : jeton du cache sur GKE, produire `cache-auth` sans `google_memorystore_auth_token` (E5a-33)

[OPS] Recherche du 2026-12-03 pour RS-10 (tâche T029, étape 20), décidée par
Lucas le 2026-12-03. Toutes les sources ont été lues le 2026-12-03.

Lecture seule : `gh api` en GET sur des dépôts publics, WebFetch sur les pages
de Google et des registres. Aucune commande `gcloud`, `tofu` ni cloud. WebSearch
n'était pas disponible dans la session : les issues ont été cherchées par l'API
de recherche de GitHub. Les pages de Google sont lues par un outil qui résume,
et les citations courtes viennent de lui. Ce qu'une source ne dit pas s'écrit
« non trouvé ».

## Le problème

Le golden crée l'instance en `TOKEN_AUTH` (`golden/saas-b2b/gcp/tofu/cache.tf`)
et déclare le secret `<nom>-cache-auth-password` sans version
(`gcp/tofu/cache_secret.tf`). La `SecretProviderClass` lit la version `1` de ce
secret (`gcp/k8s/values/secret-provider-class.yaml:53`), et le `SecretSync` en
fait le Secret `cache-auth` (`gcp/k8s/component/cache-secret-sync.yaml`). Sans
version, pas de Secret, et le volume non optionnel de l'API garde le pod à
l'arrêt. Le catalogue laisse le point ouvert (`catalog/cache.yaml`, `pending`
`token-producer` et `auth-policy`), repris à la ligne 45 du README du rendu. La
condition 18 de l'ADR-015 interdit de contourner par un jeton recopié à la main
ou par `gcloud` dans un script.

## Sources

| Réf | URL | Ce qu'elle établit |
| --- | --- | --- |
| J1 | <https://github.com/hashicorp/terraform-provider-google/releases> (API `repos/.../releases` et `tags`) | v8.12.0 du 2026-11-17, dernière release et dernier tag ; rythme hebdomadaire du 2026-10-13 au 2026-11-17 ; v7.12.0 du 2025-11-18 puis v7.13.0 du 2025-12-09 |
| J2 | <https://github.com/hashicorp/terraform-provider-google/blob/main/CHANGELOG.md> | Section « 8.13.0 (Unreleased) » vide ; en 8.8.0 (2026-10-21), `TOKEN_AUTH` et la mise à jour d'`authorization_mode` sur `google_memorystore_instance` (#30014) |
| J3 | <https://github.com/hashicorp/terraform-provider-google/blob/main/website/docs/r/memorystore_auth_token.html.markdown> | Ressource : `token_id`, `token` sensible et en clair dans l'état, `deletion_policy`, dernier jeton non supprimable |
| J4 | <https://github.com/hashicorp/terraform-provider-google/blob/main/website/docs/d/memorystore_auth_token.html.markdown> | Source de données du même nom, `token_id` requis, même avertissement sur l'état |
| J5 | <https://github.com/hashicorp/terraform-provider-google/blob/main/website/docs/d/memorystore_token_auth_user.html.markdown> | Source de données `google_memorystore_token_auth_user`, `user_id = "default"` admis |
| J6 | <https://github.com/hashicorp/terraform-provider-google/pull/30751>, <https://github.com/hashicorp/terraform-provider-google/pull/30746>, <https://github.com/GoogleCloudPlatform/magic-modules/pull/20210>, <https://github.com/GoogleCloudPlatform/magic-modules/pull/20209> | Fusions du 2026-11-18 ; commits `fb0c73b6e27d4160f2f69ae9530dd14761caafe5` et `866b42eb76859724bd9d27f12b7bc8bf5e35e29c` sur `main` |
| J7 | <https://github.com/hashicorp/terraform-provider-google/tree/v8.12.0/website/docs> | Les pages `r/` et `d/memorystore_auth_token` répondent 404 au tag v8.12.0 |
| J8 | <https://github.com/hashicorp/terraform-provider-google/tree/main/website/docs/ephemeral-resources> | Six ressources éphémères sur `main`, aucune pour Memorystore |
| J9 | <https://github.com/hashicorp/terraform-provider-google/issues/27309>, <https://github.com/hashicorp/terraform-provider-google/pull/28584>, <https://github.com/hashicorp/terraform-provider-google/pull/30014> ; recherche `repo:hashicorp/terraform-provider-google is:open memorystore auth token` | Historique fermé ; aucune issue ouverte (0 résultat) |
| J10 | <https://github.com/hashicorp/terraform-provider-google-beta/releases>, commit `16b0c3938bd858976ec889e9efc9649a98bc4a37` | google-beta : même fusion le 2026-11-18, dernière release v8.12.0 du 2026-11-17, page absente au tag |
| J11 | <https://registry.opentofu.org/v1/providers/hashicorp/google/versions> | Plus haute version : 8.12.0 ; 8.13.0 absente |
| J12 | <https://docs.cloud.google.com/memorystore/docs/valkey/manage-basic-auth> | Jeton du compte `default` créé par le service, commandes `gcloud`, deux jetons, Secret Manager conseillé, rôle `roles/memorystore.admin` |
| J13 | <https://docs.cloud.google.com/memorystore/docs/valkey/reference/rest/v1/projects.locations.instances.tokenAuthUsers.authTokens> | API v1 : `get`, `list`, `delete` ; `token` « Output only » |
| J14 | <https://docs.cloud.google.com/sdk/gcloud/reference/memorystore/instances/token-auth-users/auth-tokens/describe> | Synopsis et arguments ; variantes alpha et beta ; sortie non décrite |
| J15 | <https://docs.cloud.google.com/sdk/gcloud/reference/secrets/versions/add> | `--data-file=-` lit l'entrée standard, exemple avec un tube |
| J16 | <https://docs.cloud.google.com/memorystore/docs/valkey/release-notes> | Jeton en Preview le 2026-04-17, GA le 2026-09-18 |
| J17 | <https://docs.cloud.google.com/memorystore/docs/valkey/about-iam-auth> | IAM : jeton d'accès à `AUTH`, une heure, rôle, freinage des connexions, GLIDE et redis-py |
| J18 | <https://docs.cloud.google.com/memorystore/docs/valkey/manage-iam-auth> | IAM : rôle au projet ou à l'instance, récupération automatique conseillée, quota du backend |
| J19 | <https://github.com/StackExchange/StackExchange.Redis/blob/main/docs/Authentication.md>, <https://github.com/StackExchange/StackExchange.Redis/releases/tag/3.5.0>, commit `e6807a22cd7270dae7fe78ead0b4b58bec6b0cce` | Rotation des identifiants sur une connexion vivante et `ReauthenticateAsync`, arrivés en 3.5.0 le 2026-12-02 |
| J20 | <https://github.com/hashicorp/terraform-provider-http/releases>, <https://github.com/hashicorp/terraform-provider-http/pull/576>, <https://github.com/hashicorp/terraform-provider-http/issues/603> | Provider `http` 3.6.3 du 2026-10-21 sans ressource éphémère ; PR ouverte ; valeur éphémère refusée dans la source de données |

## 1. Le provider a-t-il la ressource ?

Oui sur la branche `main`, dans aucune release au 2026-12-03.

- `google_memorystore_auth_token`, ressource et source de données, entre dans
  `main` le 2026-11-18 à 22:08 UTC par la PR #30751, générée depuis la PR
  #20210 de magic-modules (J6). `google_memorystore_token_auth_user`,
  ressource et source de données, la précède le même jour par la PR #30746
  (magic-modules #20209) (J6).
- La dernière release reste v8.12.0, publiée le 2026-11-17 à 19:43 UTC, sans
  préversion ni tag plus récent (J1). Le registre d'OpenTofu, que le golden
  interroge, s'arrête aussi à 8.12.0 (J11). Au tag v8.12.0, les pages de la
  ressource et de la source de données répondent 404 (J7).
- Le `CHANGELOG.md` de `main` ouvre une section « 8.13.0 (Unreleased) » encore
  vide (J2). Date de la 8.13.0 : non trouvé.
- Rythme observé : une release par semaine du 2026-10-13 au 2026-11-17, puis
  plus rien, alors que `main` reçoit des commits le jour même (dernier lu :
  `85f8fdda0ce5973ea74b4b43623ab2d1263bd721`, le 2026-12-03 à 20:23 UTC) (J1).
  L'an dernier, v7.12.0 du 2025-11-18 a été suivie de v7.13.0 le 2025-12-09,
  trois semaines plus tard (J1). Ce précédent n'engage rien pour cette année.
- google-beta : même fusion le 2026-11-18, même dernière release v8.12.0, page
  absente au tag (J10). Le provider beta n'avance rien.
- Aucune ressource éphémère ne lit le jeton : la liste de `main` en compte six,
  aucune pour Memorystore (J8).
- Issues : aucune ouverte sur le sujet (J9). L'historique est fermé : #27309
  demandait `TOKEN_AUTH` (fermée le 2026-07-31) ; #28584 le documentait comme
  réservé à google-beta le même jour, avant que #30014 l'ouvre au provider
  `google` en 8.8.0, le 2026-10-21 (J2, J9). La fonction est GA chez Google
  depuis le 2026-09-18 (J16).

Ce que dit la page de la ressource, à relire par [SECU] à la publication (J3) :

- `token_id = "version-1"` prend en charge le jeton que l'API crée avec
  l'instance, sans en créer d'autre. Sans `token_id`, un nouveau jeton
  `version-N` est créé.
- `token` est sensible et masqué dans le plan, mais écrit « in the raw state as
  plain text ». La source de données porte le même avertissement (J4).
- L'API refuse de supprimer le dernier jeton d'un utilisateur. `deletion_policy
  = "ABANDON"` retire la ressource de l'état sans appeler l'API, « before
  destroying the parent user or instance ». Sans lui, le démontage bute sur le
  jeton avant d'atteindre l'instance : point nouveau pour la PR du jeton (E20-1).
- Deux jetons actifs au plus, un au moins. La rotation sans coupure passe par
  une seconde ressource sans `token_id`.

## 2. Ce que dit Google

Mode à jeton (`TOKEN_AUTH`), page « manage basic auth » (J12) :

- Le service crée le compte `default` et lui génère un jeton automatiquement.
- Lecture du jeton : console (« View auth tokens »), ou
  `gcloud memorystore instances token-auth-users auth-tokens list` et
  `... auth-tokens describe`. Création d'un second jeton :
  `gcloud memorystore instances token-auth-users create-auth-token`.
- Deux jetons par utilisateur, ce qui permet une rotation sans coupure.
- Bonne pratique : ne pas écrire le jeton dans le code ; Secret Manager y est
  présenté comme un coffre chiffré et centralisé.
- Rôle demandé : Memorystore Admin (`roles/memorystore.admin`). Un rôle plus
  étroit pour lire un jeton : non trouvé.
- TLS évite que le nom et le jeton circulent en clair.
- Date de mise à jour de la page : non trouvé.

L'API v1 expose `projects.locations.instances.tokenAuthUsers.authTokens` avec
`get`, `list` et `delete`, et le champ `token` est « Output only » (J13). La page
de `gcloud ... auth-tokens describe` donne la commande sans préfixe, avec ses
variantes alpha et beta, et les arguments `AUTH_TOKEN`, `--instance`,
`--location`, `--token-auth-user`. Elle ne décrit pas la sortie : que `describe`
affiche le jeton, non trouvé (J14).

Mode IAM (`IAM_AUTH`), pages « about » et « manage » (J17, J18) :

- Le client passe un jeton d'accès IAM à `AUTH`. Il expire une heure après son
  obtention, et peut être prolongé jusqu'à 12 heures (J17).
- Permission `memorystore.instances.connect`, rôle
  `roles/memorystore.dbConnectionUser` (J17), donné au projet ou limité à une
  instance par une condition sur `resource.name` (J18).
- « We strongly recommend that you automate access token retrieval in your
  application » (J18). Nom d'utilisateur : `default` ou l'adresse du principal.
- Une connexion déjà authentifiée reste valide après l'expiration ; une nouvelle
  échoue (J17, J18). L'IAM freine le rythme d'ouverture des connexions, sans
  dégrader le régime établi (J17). Un quota du backend IAM se reprend avec un
  recul exponentiel (J18).
- Bibliothèques nommées : Valkey GLIDE et redis-py. .NET : non trouvé (J17).
  Workload Identity ou GKE : non trouvé sur les deux pages.

## 3. Contournements

### A. Attendre la release, puis la voie de la condition 18

La PR du jeton monte le provider, écrit `google_memorystore_auth_token` avec
`user_id = "default"`, `token_id = "version-1"` et `deletion_policy =
"ABANDON"`, et passe `token` à `secret_data_wo` d'une
`google_secret_manager_secret_version`. La politique
`gcp/policy/tofu_memorystore.rego` porte déjà ces règles (ligne 282 et
suivantes) : elle refuse un `output`, un `local` et la source de données qui
lisent le jeton.

- Sécurité : le jeton est dans l'état, chiffré par OpenTofu avec la clé Cloud
  KMS (ADR-008, condition 2). Qui déchiffre l'état lit le jeton, le compte de
  plan de la CI compris (`gcp/README.md`, « Risque restant du plan sur PR »).
- Étapes manuelles : aucune de plus que l'apply. La commande unique tient.
- Coût : le délai. Release non datée (J1, J2), puis 7 jours (principe VI), puis
  la relecture [SECU]. Si le précédent de l'an dernier se répète, pas avant la
  mi-décembre ; rien ne le garantit.

### B. Étape manuelle documentée, après l'apply

L'utilisateur lit le jeton `version-1` du compte `default` et l'écrit comme
première version du secret, depuis son terminal, sans fichier : la sortie de
`gcloud memorystore instances token-auth-users auth-tokens describe version-1
--instance=<instance> --location=<région> --token-auth-user=default` (J14), réduite
au seul champ `token`, part dans un tube vers `gcloud secrets versions add
<nom>-cache-auth-password --data-file=-` (J15). La projection de `--format` qui
extrait ce champ n'est pas lue ici : syntaxe à prendre sur la page `gcloud topic
formats` avant d'écrire la commande dans un README.

- Sécurité : le jeton sort de l'état OpenTofu, ce qui est un gain. Il traverse le
  terminal de l'utilisateur, qui doit tenir `roles/memorystore.admin` (J12). La
  fin de ligne qu'un tube ajoute est retirée par l'API
  (`src/Api/Caching/CacheSettings.cs:199`, `TrimEnd('\r', '\n')`). La première
  version d'un secret neuf devrait porter le numéro 1, celui que lit déjà la
  `SecretProviderClass` ; le golden le suppose aussi pour `db-auth`, à lire au
  premier apply. La rotation se fait aussi à la main.
- Règles : B contredit la lettre de la condition 18 de l'ADR-015 (« ni jeton
  recopié à la main, ni `gcloud` dans un script »). Il faut un amendement relu
  par [SECU].
- Étapes manuelles : une commande entre l'apply et la synchronisation, et
  l'API attend jusque-là. Aucun test de la matrice ne la couvre.

### C. Authentification IAM à la place du jeton

- Sécurité : la meilleure des trois. Aucun secret statique, rien dans l'état ni
  dans Secret Manager, aucune rotation ; un rôle limité à l'instance (J18),
  donné au principal Workload Identity de l'API comme l'accès à Secret Manager.
  Ce dernier point, `roles/memorystore.dbConnectionUser` sur un membre
  `principal://` : non vérifié.
- Code : l'API lit aujourd'hui le mot de passe une fois dans un fichier
  (`CacheSettings.cs`, `ReadPassword`). Sur `gcp`, elle devrait obtenir un jeton
  d'accès par Workload Identity et le renouveler avant toute reconnexion passé
  l'heure. C'est du code propre à `gcp` dans l'API, ce que la condition 17 de
  l'ADR-015 et ENF-02 écartaient.
- Client : StackExchange.Redis documente la relecture du mot de passe à la
  reconnexion et `ReauthenticateAsync` depuis la 3.5.0, publiée le 2026-12-02
  (J19). Le golden fige 3.4.35 (`src/Api/Api.csproj:23`) ; son comportement sur
  ce point : non trouvé. La 3.5.0 n'a ses 7 jours que le 2026-12-09.
- Parité : sur `local`, Valkey garde un mot de passe, et le contrat
  `cache-auth` diverge entre les cibles.
- Règles : un ADR à part (ADR-015, condition 7), et `tofu_memorystore.rego` à
  changer, qui refuse tout mode autre que `TOKEN_AUTH`.
- Passage possible plus tard sans recréer l'instance : `authorization_mode` se
  met à jour depuis la 8.8.0 (J2). Effet sur les connexions ouvertes pendant le
  changement : non trouvé.
- Étapes manuelles : aucune. La commande unique tient.

### Écartés

- Provider google-beta : même fusion, même dernière release (J10). Et la
  politique `tofu_untrusted_code.rego` (`allowed_names`) refuse tout provider
  hors de `google` et `random`.
- Provider construit depuis `main`, ou `dev_overrides` : version non publiée,
  contraire au principe VI et au verrou des providers.
- Appel REST par le provider `http` : pas de ressource éphémère en 3.6.3, la PR
  #576 reste ouverte depuis le 2025-11-27, et l'issue #603 signale une valeur
  éphémère refusée dans la source de données (J20). La réponse irait dans
  l'état, comme en A, avec un provider de plus. Le jeton d'accès viendrait de
  `google_client_config`, que `tofu_untrusted_code.rego` refuse expressément.
- `AUTH_DISABLED` : le réseau resterait la seule barrière. La condition 7 de
  l'ADR-015 et la politique le refusent.

### Synthèse

| Option | Où vit le jeton | Étape manuelle | Commande unique | Secret dans le dépôt | Code de l'API | Disponible |
| --- | --- | --- | --- | --- | --- | --- |
| A | état chiffré, Secret Manager | aucune | oui | non | aucun | release, puis 7 jours, puis [SECU] |
| B | Secret Manager, terminal de l'utilisateur | une commande, rôle admin | non | non | aucun | après amendement de l'ADR-015 |
| C | nulle part (jeton d'accès d'une heure) | aucune | oui | non | oui, propre à `gcp` | après un ADR, un client 3.5.0 au-delà du 2026-12-09 et des mesures |

A et C gardent la commande unique et un dépôt sans secret. B garde le dépôt sans
secret, mais ajoute une étape manuelle.

## Proposition de décision pour Lucas

1. Garder `TOKEN_AUTH` et la voie A. T138 de la spec 001 reste ouverte. La PR
   du jeton monte le provider, écrit la ressource avec `token_id = "version-1"`
   et `deletion_policy = "ABANDON"`, et [SECU] relit la page publiée après les
   7 jours.
2. Se donner un repère : l'ouverture de la GATE 6. Si, à cette date, aucune
   release publiée depuis 7 jours ne porte la ressource, livrer B comme étape
   temporaire du README `gcp` du rendu, avec l'amendement de la condition 18
   relu par [SECU], et la retirer à la publication. Avis [OPS] : B plutôt que
   livrer le point ouvert, parce que sans producteur l'API ne démarre pas sur
   GCP, et le critère d'acceptation demande un dépôt qui s'y déploie.
3. Laisser C hors du MVP, sous son propre ADR, à rouvrir quand une version de
   StackExchange.Redis qui relit le mot de passe aura passé ses 7 jours et que
   la parité entre `local` et `gcp` sera tranchée.

Rien ne change dans le golden ni dans `catalog/cache.yaml` d'ici là :
`token-producer` reste `pending`, non bloquant.

## Non vérifié

- Que `gcloud ... auth-tokens describe` affiche le champ `token` (J14), et la
  syntaxe de la projection `--format` qui l'isole.
- Le délai entre la création de l'instance et la présence de `version-1` ;
  la page dit seulement que l'API le crée (J3).
- Le comportement de StackExchange.Redis 3.4.35 face à un mot de passe changé
  entre deux connexions.
- Le rôle `roles/memorystore.dbConnectionUser` sur un membre `principal://` de
  Workload Identity, avec une condition sur l'instance.
- La date de la 8.13.0.
