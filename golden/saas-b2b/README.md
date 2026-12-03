# saas-b2b

Projet de référence du blueprint SaaS B2B de CELIAN.

Ce projet a été généré par CELIAN à partir de `celian.spec.yaml`, qui reste la source de vérité : le catalogue de CELIAN en a tiré les services de chaque cible, et le blueprint SaaS B2B a rendu ce dépôt. Cette page est la vôtre, elle n'est pas écrasée à la mise à jour. Le texte du blueprint est dans [docs/blueprint.md](docs/blueprint.md).

## Démarrer

Depuis la racine du dépôt, sur un poste qui a Docker, kind, kubectl et Task :

```text
task up
```

`task up` crée le cluster local et démarre l'application. `task check` joue les contrôles statiques, `task test` les tests unitaires, `task down` retire le cluster.

La couche GCP est du code OpenTofu : le guide pas à pas est dans [gcp/README.md](gcp/README.md). Rien ne la déploie à votre place.

## À faire avant le premier apply

Chaque ligne est un champ que le catalogue de CELIAN laisse ouvert pour une brique et une cible. Il ne bloque pas la génération, mais personne n'a encore tranché : la personne nommée sur la ligne le ferme, ou accepte le risque par écrit, avant le premier apply sur la cible nommée.

- `cache` sur `local` : `client-acl-tls` est ouvert, à fermer par l'équipe du projet. Le moteur reste utilisable, la compatibilité du client se vérifie dans l'application.
- `cache` sur `local` : `netpol-kind` est ouvert, à fermer par l'équipe du projet. E13 vérifie sous kind qu'un pod non admis n'atteint pas 6379 (condition 6 de l'ADR-015) ; le rendu n'en dépend pas, le champ se ferme sur E13.
- `cache` sur `local` : `sizing-measure` est ouvert, à fermer par la personne qui suit les coûts. Dimensionnement seulement, le service reste celui de l'ADR-015.
- `gitops` sur `local` : `flux-controllers` est ouvert, à fermer par l'équipe du projet. Le blueprint livre quatre contrôleurs (source, kustomize, helm, notification), choisis à T139 de la spec 001 (RS-14) ; la question 4 de l'ADR-010 reste à clore.
- `gitops` sur `local` : `flux-source` est ouvert, à fermer par la personne qui lance le premier apply. Le golden repo livre Flux avec sa liaison suspendue et sans source ; la source réelle reste à choisir.
- `identity` sur `local` : `chemin-interne-api` est ouvert, à fermer par l'équipe du projet. Le blueprint lit les clés par le Service de Keycloak (AUTH_KEYS_URI, KC_HOSTNAME_BACKCHANNEL_DYNAMIC) et E29 essaie ce chemin sous kind ; le rendu n'en dépend pas, le champ se ferme sur E29.
- `identity` sur `local` : `memoire-limite` est ouvert, à fermer par la personne qui suit les coûts. La limite mesurée tient le profil standard sur un portable de 8 Gio, l'écart porte sur la marge.
- `identity` sur `local` : `networkpolicy-kind` est ouvert, à fermer par l'équipe du projet. La politique du blueprint n'ouvre ni 7800 ni 57800 (local/identity/network-policy.yaml) ; E29 vérifie 8080 et 9000 sous kind, pas ces deux ports. Le rendu n'en dépend pas.
- `identity` sur `local` : `quay-via-zot` est ouvert, à fermer par l'équipe du projet. Le blueprint sert quay.io par le zot unique (local/mirror/certs.d/quay.io/hosts.toml) ; E10 ne lit pas encore keycloak dans le journal du miroir, le rendu n'en dépend pas.
- `identity` sur `local` : `root-fs-lecture` est ouvert, à fermer par l'équipe du projet. Racine de Keycloak inscriptible, un intrus dans le pod peut y écrire. Repris dans le README généré.
- `kubernetes-cluster` sur `local` : `mirror-layout` est ouvert, à fermer par l'équipe du projet. Le blueprint retient un zot pour tous les amonts (local/mirror/zot/config.json) et E10, le test T2, couvre le profil standard (T142 de la spec 001) ; le champ se ferme sur E10.
- `kubernetes-cluster` sur `local` : `nonroot-uid` est ouvert, à fermer par l'équipe du projet. Le blueprint lance zot sous l'UID 65532, sans capacité, racine en lecture seule (local/scripts/mirror.sh) ; l'essai E23 (T125 de la spec 001) le vérifie, le champ se ferme sur E23.
- `test-mail` sur `local` : `limites-memoire` est ouvert, à fermer par la personne qui suit les coûts. Réglages de la couche locale, qui ne touchent ni au service ni à son choix.
- `test-mail` sur `local` : `netpol-kind` est ouvert, à fermer par l'équipe du projet. E31 vérifie la NetworkPolicy sous kind en profil standard (condition 4 de l'ADR-014) ; le rendu n'en dépend pas, le champ se ferme sur E31.
- `test-mail` sur `local` : `scan-trivy` est ouvert, à fermer par le relecteur sécurité. Sans couverture, R-36 le consigne comme écart connu ; l'usage de l'option n'en dépend pas.
- `test-mail` sur `local` : `version-1-34-1` est ouvert, à fermer par l'équipe du projet. Le condensat de 1.34.0 reste valide ; la mise à jour passe par Renovate après le délai de 7 jours.
- `test-mail` sur `local` : `webroot-gateway` est ouvert, à fermer par l'équipe du projet. E31 vérifie /mail/readyz et le WebSocket de l'interface à travers la passerelle, en profil standard ; le rendu n'en dépend pas, le champ se ferme sur E31.
- `cache` sur `gcp` : `auth-policy` est ouvert, à fermer par le relecteur sécurité. Le blueprint pose TOKEN_AUTH et TLS, que S15 exige ; aucune google_memorystore_acl_policy n'est écrite et son effet sous TOKEN_AUTH n'est pas vérifié, à trancher avant un apply réel.
- `cache` sur `gcp` : `client-tls` est ouvert, à fermer par l'équipe du projet. La validation applicative se fait dans l'application, sans changer l'option du catalogue.
- `cache` sur `gcp` : `engine-version` est ouvert, à fermer par l'équipe du projet. La valeur 9.1 est déjà décidée et servie par défaut, la confirmation ne change pas l'option.
- `cache` sur `gcp` : `price` est ouvert, à fermer par la personne qui lance le premier apply. Le prix ne bloque pas l'usage technique, il se lit avant le premier apply.
- `cache` sur `gcp` : `psc-ports` est ouvert, à fermer par l'équipe du projet. La politique Private Service Connect du blueprint n'a aucun réglage de port (cache.tf) : le rendu n'a rien à fixer, les ports se relisent avant un apply réel.
- `cache` sur `gcp` : `token-producer` est ouvert, à fermer par l'équipe du projet. Le secret cache-auth est déclaré sans version (cache_secret.tf), le rendu n'en dépend pas ; sur GKE, l'API n'a aucun jeton du cache avant google_memorystore_auth_token dans le provider.
- `gateway` sur `gcp` : `gateway-class` est ouvert, à fermer par l'équipe du projet. Le golden repo pose la classe gke-l7-global-external-managed (S07, test e16) ; la personne qui suit les coûts confirme le choix sans changer le rendu.
- `gitops` sur `gcp` : `configmanagement-api` est ouvert, à fermer par l'équipe du projet. Le blueprint active gkehub et gkeconnect, aucune autre API pour Config Sync, faute de nom sourcé (RS-16) ; le rendu n'en dépend pas, le premier apply tranche.
- `gitops` sur `gcp` : `metrics-export` est ouvert, à fermer par l'équipe du projet. Aucun attribut de config_sync ne porte la coupure en 8.12.0, le blueprint ne l'écrit pas (commentaire de config_sync.tf) ; elle se lit sur GKE au premier apply.
- `gitops` sur `gcp` : `pod-billing` est ouvert, à fermer par la personne qui suit les coûts. Question de coût, sans effet sur le rendu ; la personne qui suit les coûts la chiffre pour le budget du projet.
- `gitops` sur `gcp` : `x86-nodes` est ouvert, à fermer par l'équipe du projet. Le golden repo vise Autopilot sans réglage de nœuds ; la garantie x86 se vérifie sur GKE au premier apply.
- `secrets` sur `gcp` : `existing-secret` est ouvert, à fermer par l'équipe du projet. Un cluster créé par le blueprint n'a aucun Secret db-auth ni cache-auth ; si un cluster réutilisé en a un, gcp/README.md interdit d'y déployer avant le test de la condition 3 de l'ADR-007.
- `secrets` sur `gcp` : `secret-region` est ouvert, à fermer par l'équipe du projet. Le blueprint crée chaque secret dans la seule région du cluster ; seul un secret réutilisé (existing_secrets) peut être global, cas que tranche le test de la condition 3 de l'ADR-007.
- `secrets` sur `gcp` : `sync-billing` est ouvert, à fermer par la personne qui suit les coûts. Question de coût, sans effet sur le rendu ; la personne qui suit les coûts la chiffre pour le budget du projet.

## Régler le dépôt GitHub

Une fois le dépôt créé sur GitHub et le premier commit poussé, lancez une fois, depuis un terminal où `gh` est connecté avec un compte qui a les droits d'administration du dépôt :

```text
scripts/github/apply-settings.sh
```

Le script pose la fusion en squash seule, les permissions des workflows en lecture, l'approbation des contributeurs externes et le ruleset de `.github/rulesets/main.json`, qui demande la relecture des propriétaires de `.github/CODEOWNERS` (ce que cela garantit à zéro approbation est dit plus bas). Aucun workflow ne le lance et il ne contient aucun jeton : un workflow qui poserait ces réglages demanderait un secret d'administration dans le dépôt. Relancez-le après un `copier update`.

Tant qu'il n'a pas tourné, rien n'impose la relecture des propriétaires. Sur un dépôt privé, GitHub peut refuser les rulesets selon l'offre : le script le dit et liste les règles à poser à la main. Si vous êtes le seul propriétaire et l'auteur de toutes les PR, vérifiez sur une PR d'essai que la relecture obligatoire ne vous bloque pas : GitHub ne documente pas ce cas, et CELIAN ne l'a pas testé.

Le ruleset demande zéro approbation et la relecture des propriétaires. La documentation de GitHub ne dit pas si cette relecture s'applique à zéro approbation : rien ne prouve qu'elle soit exigée. Si l'équipe compte deux personnes, passez `required_approving_review_count` à 1 dans `.github/rulesets/main.json`, relancez le script et essayez sur une PR. Le script pose aussi `can_approve_pull_request_reviews=true` (release-please en a besoin) : un workflow du dépôt peut donc approuver une PR, alors gardez des personnes, jamais le compte d'un workflow, dans `.github/CODEOWNERS`. Si GitHub refuse la lecture des rulesets, le script sort en code 3 : les autres réglages sont posés, le ruleset ne l'est pas.

## Pour aller plus loin

[docs/blueprint.md](docs/blueprint.md) décrit le blueprint : prérequis, commandes, profils, sécurité, intégration continue et dépannage.
