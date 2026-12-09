# Catalogue des services

Le catalogue est le seul endroit du générateur qui nomme un service concret (principe II). La spec du projet déclare une brique abstraite, `postgres` ou `redis` par exemple ; le catalogue dit quel service la porte sur chaque cible. Le format est fixé par [ADR-009](../docs/adr/ADR-009-catalogue.md), au statut proposé jusqu'à la GATE 1.

## Un fichier par brique

Chaque brique a son fichier `catalog/<id>.yaml`, où `<id>` est le nom abstrait de la brique. Le fichier est validé par le JSON Schema [`schema/catalog-entry.schema.json`](../schema/catalog-entry.schema.json) (JSON Schema 2020-12, comme la spec, [ADR-001](../docs/adr/ADR-001-format-spec.md)), puis par le contrôle du catalogue en CI, qui vérifie ce que le schéma ne sait pas exprimer : les dates par rapport au jour, le nom du fichier, les liens vers les ADR et les BENCH, la liste blanche des licences.

Exemple réel : [`kubernetes-cluster.yaml`](kubernetes-cluster.yaml). Exemple minimal fictif : [`tests/catalog/valid/minimal.yaml`](../tests/catalog/valid/minimal.yaml).

Les clés sont en anglais, les textes libres (`summary`, `detail`, `establishes`, `note`, `notes`, `choose_when`) en français.

### Champs de la brique

| Clé | Obligatoire | Contenu |
| --- | --- | --- |
| `schema_version` | oui | `1` ou `2`, la version du schéma suivie. La version 2 (ADR-022) ajoute `abstract_value`, le type `absent`, `companions`, `individual`, trois standards et `blocking`. Une entrée en version 1 reste valide |
| `abstract_value` | version 2 : oui si `declared_by` vaut `spec`, refusé sinon | Valeur abstraite de la spec que l'entrée sert (`postgres`, `redis`, `gateway-api`, `kubernetes-secret`). Le fichier porte le nom de la brique, la spec porte la valeur : la résolution refuse une valeur que l'entrée ne sert pas |
| `id` | oui | Nom abstrait, en minuscules et tirets, identique au nom du fichier |
| `summary` | oui | Ce que la brique apporte, en une ligne |
| `declared_by` | oui | `spec` si la spec déclare la brique, `target` si elle découle de la cible (le cluster Kubernetes, par exemple) |
| `targets` | oui | Une entrée par cible du MVP, `local` et `gcp`, les deux obligatoires (ENF-02) |

### Champs d'une cible

Une cible est de type `oss` (composant libre que le projet généré fait tourner) ou `managed` (service managé du fournisseur cloud). Un troisième type, `absent`, dit qu'aucun service ne tourne sur une cible cloud (voir « Type `absent` » plus bas). La cible `local` n'accepte que `oss` (principe III). La cible `gcp` porte une option, ou deux : voir « Options d'hébergement sur une cible cloud » plus bas.

| Clé | `oss` | `managed` | Contenu |
| --- | --- | --- | --- |
| `type` | oui | oui | `oss` ou `managed` |
| `service` | oui | oui | Nom du service ou du projet |
| `version` | oui | facultatif | Version exacte, jamais une plage ni `latest`. Pour un service managé, la version du moteur quand le fournisseur en propose plusieurs |
| `license` | oui | interdit | Expression SPDX, `Apache-2.0` par exemple. Un service managé n'en a pas : il est propriétaire et tourne sous les conditions du fournisseur |
| `provider` | interdit | oui | Fournisseur : `google` dans le MVP |
| `governance.model` | oui | oui, `single-vendor` | `foundation`, `community` (organisation sans fondation), `single-vendor` ou `individual` (une personne, sans organisation derrière le projet ; version 2) |
| `governance.body` | oui | oui | La fondation, l'organisation ou l'entreprise : `CNCF`, `Google` |
| `governance.detail` | facultatif | facultatif | Où le projet se situe dans cette structure |
| `status` | oui | oui | `active`, `maintenance` ou `archived`. Le contrôle échoue sur tout sauf `active` |
| `last_release_on` | oui | interdit | Date de la dernière release amont |
| `verified_on` | oui | oui | Date de la dernière vérification complète, égale au `read_on` le plus récent des sources |
| `standards` | oui | oui | Standards ouverts exposés, voir plus bas. Une liste vide est permise et veut dire que la couche de cible porte toute la différence |
| `sources` | oui, au moins une | oui, au moins une | `url` en `https://`, `read_on`, et `establishes` (facultatif mais attendu) : ce que la source établit |
| `decisions.adr` | oui | oui | ADR qui a fait entrer le service, `ADR-004` par exemple |
| `decisions.bench` | facultatif | facultatif | BENCH qui fonde l'ADR. Un service managé imposé par le principe III peut ne pas en avoir |
| `artifacts` | facultatif | interdit | Condensat SHA-256 d'un binaire téléchargé, par plateforme (`darwin-arm64`, `darwin-amd64`, `linux-amd64`, `linux-arm64`), avec sa source et sa date |
| `companions` | facultatif | interdit | Version 2 : composants que la cible fait tourner avec son service, le miroir de registres de `local` par exemple (ADR-011). Chacun porte `service`, `version`, `license`, `governance`, `status`, `last_release_on`, `verified_on`, `sources`, `decisions`, et facultativement `pending`, `notes` et `profiles` (les profils `lite` et `standard` qui ont besoin du composant ; absent, toute combinaison qui fait tourner l'option en a besoin, ADR-022). Il passe les mêmes contrôles que l'entrée, à son propre chemin |
| `pending` | facultatif | facultatif | Champs encore ouverts : `topic`, `owner` (tag de rôle ou `Lucas`), `note`, et en version 2 `blocking` et `blocking_reason` (voir « Champ inconnu ») |
| `notes` | facultatif | facultatif | Remarque libre, 500 caractères au plus |
| `choose_when` | `gcp` seulement, alors obligatoire | `gcp` seulement, obligatoire en liste | Critères de choix de l'option, une ligne en français |
| `validation` | `gcp` seulement, alors obligatoire | `gcp` seulement, obligatoire en liste | `covered` ou `not-covered` : la matrice de validation exerce ou non l'option |
| `offered` | `gcp` seulement, alors obligatoire | `gcp` seulement, obligatoire en liste | `true` si l'entretien peut proposer l'option. Jamais `true` quand `validation` vaut `not-covered` |

### Options d'hébergement sur une cible cloud

Depuis la constitution 2.0.0 (principe III, [`constitution.md`](../.specify/memory/constitution.md)), le service managé n'est plus imposé sur un cloud : l'entretien choisit, brique par brique, entre managé, auto-hébergé dans le cluster et hybride, avec une raison écrite. Le catalogue liste donc, par cible cloud, l'option managée et l'option auto-hébergée quand les deux existent, chacune avec ses faits. Le principe V départage entre options de même nature, jamais entre managé et auto-hébergé. Le complément du 2026-11-26 de l'[ADR-009](../docs/adr/ADR-009-catalogue.md) fixe le cadre.

`targets.gcp` prend deux formes :

- une option seule, comme avant : `type: managed` ou `type: oss` directement sous `gcp` ;
- une liste de deux options, le service managé d'abord, le composant libre ensuite.

```yaml
  gcp:
    - type: managed
      # faits du service managé, puis :
      choose_when: Quand l'équipe ne veut pas exploiter la brique.
      validation: covered
      offered: true
    - type: oss
      # faits du composant libre, puis :
      choose_when: Quand la portabilité compte plus que l'exploitation.
      validation: not-covered
      offered: false
```

Ce que le schéma exige :

- chaque option de la liste porte `choose_when`, `validation` et `offered` ;
- une option `oss` sur `gcp` les porte aussi quand elle est seule ;
- une option `managed` seule peut les omettre : les entrées écrites avant ce changement restent valides telles quelles ;
- `validation: not-covered` impose `offered: false`, et `offered` demande `validation`. Une option que la matrice ne couvre pas n'est jamais proposée par l'entretien (principe I) ;
- `local` refuse ces trois champs : pas de choix d'hébergement en local.

`managed_gap` n'existe plus : un composant libre sur un cloud n'a plus à justifier l'absence de service managé. Aucune entrée du catalogue ne l'employait, et le schéma le refuse comme n'importe quelle clé inconnue.

Ajouter une option auto-hébergée sur `gcp` demande ses faits vérifiés et datés (principe VIII), un ADR, et une validation dans la matrice avant de passer `validation` à `covered` (principe I). Tant que la matrice ne l'exerce pas, l'option s'écrit avec `validation: not-covered` et `offered: false`.

Les dates s'écrivent `"AAAA-MM-JJ"`, entre guillemets. Sans guillemets, PyYAML les lit comme des dates Python et le schéma les refuse. Les condensats aussi s'écrivent entre guillemets.

### Champ inconnu

On n'invente jamais une valeur. Un champ obligatoire inconnu empêche l'entrée d'exister : on la crée quand on sait le remplir. Un choix encore ouvert qui n'est pas un champ du schéma (le mode du cluster GKE, un condensat pour une autre plateforme) va dans `pending`, avec le rôle qui le tranchera.

Une cible qui a des `pending` est une entrée valide du catalogue. Le contrôle du catalogue les liste sans échouer, en comptant les champs bloquants et les autres.

Depuis la version 2 (décision du DSI sur H14, confirmée par Lucas à la GATE 3, ADR-022), chaque champ ouvert dit s'il bloque l'usage de l'option :

- `blocking: true`, valeur par défaut quand la clé manque : le champ empêche la résolution de l'option, et aucun blueprint ne peut encore s'en servir (principe IV). Le schéma refuse alors `blocking_reason` : la raison s'écrit en commentaire sous le champ. Depuis la décision de Lucas du 2026-12-03 (ADR-022, E5a-36), le catalogue en porte trois, sur `identity` en `gcp`, option qu'aucune combinaison ne tire ;
- `blocking: false` : l'option reste utilisable, et `blocking_reason` dit en une ligne pourquoi le champ n'y change rien. La clé est obligatoire avec `false` et refusée sinon ;
- la résolution refuse un champ bloquant (`[pending]`) et avertit pour un champ non bloquant : `celian validate` écrit `warning: <brique> on <cible>: <champ> open, owner <porteur>`. Le champ bloquant d'un compagnon ne refuse que les profils qui en ont besoin (`profiles`).

### Type `absent` (version 2)

Sur une cible cloud, quand rien ne tourne et qu'aucun service managé ne joue le rôle (ADR-014), l'entrée écrit `type: absent` au lieu de se taire. Quatre règles :

1. permis sur `gcp` seulement, jamais sur `local` : le cluster local fait tourner toutes les briques de son profil ;
2. permis pour une brique `declared_by: target` seulement : une brique déclarée par la spec existe sur les deux cibles ;
3. obligatoires : `type`, `reason` (500 caractères au plus), `readme_gap` (la ligne d'écart du README, sur une ligne), `verified_on`, `sources` et `decisions`. Facultatifs : `pending`, `notes`. Tout le reste est refusé : `service`, `version`, `license`, `provider`, `governance`, `status`, `last_release_on`, `standards`, `artifacts`, `managed_gap` ;
4. les échéances de six mois s'appliquent comme ailleurs, et l'avertissement « aucun standard en commun » ne s'applique pas à une brique qui a une cible `absent`.

### Standards exposés

Le standard est ce que la cible `local` et la cible `gcp` ont en commun, donc ce qui tient le principe II. Les valeurs admises sont dans le schéma ; en ajouter une passe par une PR qui modifie le schéma et ce tableau, avec sa source.

| Valeur | Standard | Ce qui est vérifié | Source, avec sa date de lecture |
| --- | --- | --- | --- |
| `kubernetes-api` | API de Kubernetes | Kubernetes est gradué à la CNCF depuis le 2018-03-06 | <https://www.cncf.io/projects/kubernetes/>, lue le 2026-11-19 |
| `gateway-api` | Gateway API de Kubernetes | Fait partie de SIG Network, sous Apache-2.0 | <https://github.com/kubernetes-sigs/gateway-api>, lue le 2026-11-19 |
| `postgresql-protocol` | Protocole frontend/backend de PostgreSQL | Version 3.2, introduite avec PostgreSQL 18, rétrocompatible avec la 3.0. Gouvernance à vérifier à l'entrée de la brique `postgres` | <https://www.postgresql.org/docs/current/protocol.html>, lue le 2026-11-19 |
| `resp` | REdis Serialization Protocol | Protocole des clients de Valkey, conçu pour Redis | <https://valkey.io/topics/protocol/>, lue le 2026-11-19 |
| `otlp` | OpenTelemetry Protocol | OpenTelemetry est gradué à la CNCF depuis le 2026-05-11 | <https://www.cncf.io/projects/opentelemetry/>, lue le 2026-11-19 |
| `jwt` | JSON Web Token (RFC 7519) | Standards Track, statut Proposed Standard, mai 2015 ; mise à jour par la RFC 7797 et la RFC 8725 | <https://www.rfc-editor.org/info/rfc7519>, lue le 2026-12-01 |
| `openid-connect` | OpenID Connect Core 1.0 | Version « Final », « incorporating errata set 2 » du 2023-12-15 ; « a simple identity layer on top of the OAuth 2.0 protocol » | <https://openid.net/specs/openid-connect-core-1_0.html>, lue le 2026-12-01 |
| `smtp` | Simple Mail Transfer Protocol (RFC 5321) | Standards Track, statut Draft Standard, octobre 2008 ; remplace la RFC 2821, mise à jour par la RFC 7504 | <https://www.rfc-editor.org/info/rfc5321>, lue le 2026-12-01 |

## Briques du catalogue

État au 2026-12-03, neuf entrées. Les champs ouverts bloquants de chaque cible se lisent dans la sortie du contrôle (`pre-commit run catalog-check --all-files`) ; ils décident si un blueprint peut s'en servir (ADR-022, accepté le 2026-12-03). Au 2026-12-03, le contrôle rend 0 erreur et 11 avertissements : 36 champs ouverts, dont 3 bloquants (`identity` sur `gcp`, E5a-36), et `secret-scanner` sans standard commun aux deux cibles.

| Brique | Déclarée par | Valeur abstraite | `local` | `gcp` |
| --- | --- | --- | --- | --- |
| [`cache`](cache.yaml) | `spec` | `redis` | Valkey, `oss` | Memorystore for Valkey, `managed`, ou chart Helm `valkey`, `oss` (non couvert, non proposé) |
| [`database`](database.yaml) | `spec` | `postgres` | PostgreSQL, `oss` | Cloud SQL for PostgreSQL, `managed`, ou CloudNativePG, `oss` (non couvert, non proposé) |
| [`gateway`](gateway.yaml) | `spec` | `gateway-api` | Envoy Gateway, `oss` | contrôleur Gateway de GKE, `managed` |
| [`gitops`](gitops.yaml) | `target` | aucune | Flux, `oss` | Config Sync, `managed` |
| [`identity`](identity.yaml) | `target` | aucune | Keycloak, `oss` | Identity Platform, `managed` (non couvert, non proposé) |
| [`kubernetes-cluster`](kubernetes-cluster.yaml) | `target` | aucune | kind, `oss`, avec le composant zot | GKE Autopilot, `managed` |
| [`secret-scanner`](secret-scanner.yaml) | `target` | aucune | Betterleaks, `oss` | Betterleaks, `oss` |
| [`secrets`](secrets.yaml) | `spec` | `kubernetes-secret` | API Secret de Kubernetes, `oss` | Secret Manager, `managed` |
| [`test-mail`](test-mail.yaml) | `target` | aucune | Mailpit, `oss` | `absent` (aucun service ne joue le rôle) |

Types de cible : `oss`, `managed`, `absent`. Gouvernance : `foundation`, `community`, `single-vendor`, `individual`. Les champs de chaque cible sont décrits plus haut.

## Ce qui n'entre pas au catalogue

- Les outils du générateur : Copier, python-jsonschema, la CLI. Ils sont tracés dans leurs BENCH et figés dans le verrou de la CLI (ADR-001, ADR-002, ADR-003).
- Les condensats d'images de conteneurs : ils vivent dans le blueprint, que Renovate met à jour. Les écrire aussi ici ferait deux sources pour une même valeur.
- Une techno écartée ou piégée. Le catalogue ne tient que ce qu'un blueprint peut utiliser. Les pièges connus du brief (section 5) servent de liste de contrôle à l'entrée de la brique concernée ; ils ne sont pas une source et se revérifient comme tout autre fait.

## Ajouter une entrée

1. Le service a son ADR, et son BENCH si le choix est structurant. Sur `gcp`, un service managé seul n'a pas besoin de BENCH, mais le choix entre deux services managés, ou l'ajout d'une option auto-hébergée, passe par un ADR.
2. Créer `catalog/<id>.yaml` en partant de l'exemple minimal.
3. Remplir chaque champ depuis une source officielle, lue le jour même : dépôt ou site du projet, page de la fondation, documentation du fournisseur. Un blog, un guide tiers ou un résultat de recherche ne compte pas (principe VIII).
4. Vérifier les principes au passage :
   - sur `local`, une licence libre approuvée par l'OSI et présente dans [`scripts/catalog/accepted-licenses.yaml`](../scripts/catalog/accepted-licenses.yaml), la liste blanche écrite par CELIAN (principe III). Une licence absente s'y ajoute par une PR relue par [SECU], avec sa page sur opensource.org et sa date de lecture ;
   - à fonctionnalité comparable, un projet de fondation plutôt qu'un éditeur unique (principe V) ; sur `gcp`, entre deux variantes managées, celle dont le moteur ou l'interface est porté par une fondation (ADR-009) ;
   - aucun critère éliminatoire du principe VI : dépôt archivé ou en maintenance, aucune release depuis 12 mois.
5. Écrire chaque source avec la date de lecture, et `verified_on` égal à la plus récente.
6. Mettre dans `pending` ce qui reste ouvert, avec son porteur.

## Revérifier une entrée

Une entrée vérifiée il y a plus de six mois fait échouer la CI (ADR-009), comme une source lue il y a plus de six mois, même quand une autre source a été relue depuis. Le contrôle prévient pendant le dernier mois.

1. Relire chaque source de chaque cible. Mettre à jour `read_on` de chacune, puis `verified_on`.
2. Si rien n'a changé, la PR ne touche que les dates.
3. Si un fait a changé (licence, statut, gouvernance, dernière release, version), corriger le champ. Un changement de licence ou de statut, ou un critère éliminatoire touché, demande un nouvel ADR : on ne se contente pas de mettre la date à jour.
4. Ne jamais avancer `verified_on` sans avoir relu les sources. Le contrôle exige qu'il soit égal au `read_on` le plus récent, et fait expirer chaque source six mois après son propre `read_on`.

## Contrôles en CI

Le contrôle est [`scripts/catalog/check_catalog.py`](../scripts/catalog/check_catalog.py), lancé par le hook pre-commit `catalog-check`. Sur chaque PR et chaque push sur `main` (job `pre-commit` de `ci.yml`, obligatoire pour fusionner), et chaque lundi sur `main` (`catalog-freshness.yml`), toutes les entrées passent le contrôle, modifiées ou non. Il échoue si :

- le fichier n'est pas en UTF-8, porte une clé en double, un alias ou une clé de fusion `<<` ;
- le fichier ne passe pas le schéma, y compris une option `not-covered` marquée `offered: true` ou une option cloud sans `choose_when` ;
- une chaîne finit par un saut de ligne : un bloc `>` ou `|` sans `-` en garde un, et le `pattern` du schéma le laisse passer ;
- le nom du fichier diffère de `id`, ou deux fichiers portent le même `id` ;
- `catalog/` contient autre chose que des fichiers `<id>.yaml` et ce README, ou un lien symbolique, refusé sans être suivi ;
- une date est impossible ou postérieure au jour, compté en UTC ;
- `verified_on` ou le `read_on` d'une source date de six mois ou plus, ou `verified_on` diffère du `read_on` le plus récent ;
- une cible `oss` n'a pas eu de release depuis 12 mois (principe VI) ;
- `status` vaut autre chose que `active` ;
- un ADR ou un BENCH cité n'a pas de fichier `docs/adr/ADR-XXX-*.md` ou `docs/benchmarks/BENCH-XXX-*.md` ;
- une licence `oss` n'est pas dans `scripts/catalog/accepted-licenses.yaml` ou n'y est pas écrite à l'identique, quel que soit l'opérateur (`AND`, `OR`), ou une exception après `WITH` n'y est pas ;
- deux condensats portent la même plateforme.

Il avertit, sans échouer, quand `verified_on` ou une source entre dans son dernier mois, quand `local` et `gcp` n'ont aucun standard en commun, quand une cible a des `pending`, et quand une licence est marquée à copyleft réseau (AGPL) dans la liste blanche : l'ADR de la brique dit alors comment le projet généré s'y conforme.

Les règles du contrôle s'appliquent à chaque option d'une cible, au chemin de l'option (`targets/gcp/1/verified_on` pour la seconde d'une liste). L'avertissement sur les standards compte ceux de toutes les options d'une cible.

Chaque message donne le fichier, le chemin JSON du champ et la règle, par exemple :

```text
error: catalog/x.yaml: targets/local/license: [license] 'BUSL-1.1' is not in the CELIAN license allowlist: adding one takes a PR reviewed by [SECU]
```

En local, `pre-commit run catalog-check --all-files` lance le contrôle à la date du jour, et `pre-commit run catalog-check-tests --all-files` ses tests. Le script accepte `--today AAAA-MM-JJ` pour voir l'état du catalogue à une autre date. Avec `--list-expiry`, il liste à la place des constats chaque date qui expire, triée : la date d'expiration, l'entrée, le chemin du champ, la règle (`stale-verification` et `stale-source` à six mois, `release-age` à douze) et la date du champ, séparées par une espace. Les composants et les cibles `absent` y figurent comme les autres options, les condensats d'artefact n'y figurent pas. Un catalogue invalide imprime ses constats et aucune liste. La liste blanche des licences, `scripts/catalog/accepted-licenses.yaml`, porte pour chaque identifiant sa page sur opensource.org, sa date de lecture et l'attribution CC-BY-4.0 du contenu de ce site.
