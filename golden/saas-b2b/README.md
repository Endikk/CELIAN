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
- `cache` sur `local` : `netpol-kind` est ouvert, à fermer par l'équipe du projet. La politique réseau est une couche du blueprint, le choix du moteur n'en dépend pas.
- `cache` sur `local` : `sizing-measure` est ouvert, à fermer par la personne qui suit les coûts. Dimensionnement seulement, le service reste celui de l'ADR-015.
- `gitops` sur `local` : `flux-controllers` est ouvert, à fermer par l'équipe du projet. Le golden repo livre les quatre contrôleurs (source, kustomize, helm, notification) ; l'ADR-010 reste à confirmer par l'équipe du projet.
- `gitops` sur `local` : `flux-source` est ouvert, à fermer par la personne qui lance le premier apply. Le golden repo livre Flux avec sa liaison suspendue et sans source ; la source réelle reste à choisir.
- `identity` sur `local` : `chemin-interne-api` est ouvert, à fermer par l'équipe du projet. Le golden repo tourne avec ce champ ouvert ; le README du projet généré le reprend dans « à faire avant le premier apply ».
- `identity` sur `local` : `memoire-limite` est ouvert, à fermer par la personne qui suit les coûts. La limite mesurée tient le profil standard sur un portable de 8 Gio, l'écart porte sur la marge.
- `identity` sur `local` : `networkpolicy-kind` est ouvert, à fermer par l'équipe du projet. Le golden repo tourne avec ce champ ouvert ; le README du projet généré le reprend dans « à faire avant le premier apply ».
- `identity` sur `local` : `quay-via-zot` est ouvert, à fermer par l'équipe du projet. Le golden repo tourne avec ce champ ouvert ; le README du projet généré le reprend dans « à faire avant le premier apply ».
- `identity` sur `local` : `root-fs-lecture` est ouvert, à fermer par l'équipe du projet. Racine de Keycloak inscriptible, un intrus dans le pod peut y écrire. Repris dans le README généré.
- `kubernetes-cluster` sur `local` : `mirror-layout` est ouvert, à fermer par l'équipe du projet. Le golden repo tourne avec ce champ ouvert ; le README du projet généré le reprend dans « à faire avant le premier apply ».
- `kubernetes-cluster` sur `local` : `nonroot-uid` est ouvert, à fermer par l'équipe du projet. Zot tourne en root si l'essai non root échoue ; l'équipe du projet essaie, le relecteur sécurité tranche. Repris dans le README généré.
- `test-mail` sur `local` : `limites-memoire` est ouvert, à fermer par la personne qui suit les coûts. Réglages de la couche locale, qui ne touchent ni au service ni à son choix.
- `test-mail` sur `local` : `netpol-kind` est ouvert, à fermer par l'équipe du projet. Contrôle de la matrice à l'étape 16 ; le choix de l'outil ne change pas.
- `test-mail` sur `local` : `scan-trivy` est ouvert, à fermer par le relecteur sécurité. Sans couverture, R-36 le consigne comme écart connu ; l'usage de l'option n'en dépend pas.
- `test-mail` sur `local` : `version-1-34-1` est ouvert, à fermer par l'équipe du projet. Le condensat de 1.34.0 reste valide ; la mise à jour passe par Renovate après le délai de 7 jours.
- `test-mail` sur `local` : `webroot-gateway` est ouvert, à fermer par l'équipe du projet. Contrôle de la matrice avant la livraison du profil standard ; l'option reste décrite par l'ADR-014.
- `cache` sur `gcp` : `auth-policy` est ouvert, à fermer par le relecteur sécurité. Le golden repo tourne avec ce champ ouvert ; le README du projet généré le reprend dans « à faire avant le premier apply ».
- `cache` sur `gcp` : `client-tls` est ouvert, à fermer par l'équipe du projet. La validation applicative se fait dans l'application, sans changer l'option du catalogue.
- `cache` sur `gcp` : `engine-version` est ouvert, à fermer par l'équipe du projet. La valeur 9.1 est déjà décidée et servie par défaut, la confirmation ne change pas l'option.
- `cache` sur `gcp` : `price` est ouvert, à fermer par la personne qui lance le premier apply. Le prix ne bloque pas l'usage technique, il se lit avant le premier apply.
- `cache` sur `gcp` : `psc-ports` est ouvert, à fermer par l'équipe du projet. Le golden repo tourne avec ce champ ouvert ; le README du projet généré le reprend dans « à faire avant le premier apply ».
- `cache` sur `gcp` : `token-producer` est ouvert, à fermer par l'équipe du projet. Le golden repo tourne avec ce champ ouvert ; le README du projet généré le reprend dans « à faire avant le premier apply ».
- `gateway` sur `gcp` : `gateway-class` est ouvert, à fermer par l'équipe du projet. Le golden repo pose la classe gke-l7-global-external-managed (S07, test e16) ; la personne qui suit les coûts confirme le choix sans changer le rendu.
- `gitops` sur `gcp` : `configmanagement-api` est ouvert, à fermer par l'équipe du projet. Le golden repo n'active pas cette API à part, la fonction de flotte l'active seule d'après RS-16 ; le premier apply le confirme.
- `gitops` sur `gcp` : `metrics-export` est ouvert, à fermer par l'équipe du projet. Le golden repo laisse la coupure en commentaire dans config_sync.tf ; elle se lit sur GKE au premier apply.
- `gitops` sur `gcp` : `pod-billing` est ouvert, à fermer par la personne qui suit les coûts. Question de coût, sans effet sur le rendu ; la personne qui suit les coûts la chiffre pour le budget du projet.
- `gitops` sur `gcp` : `x86-nodes` est ouvert, à fermer par l'équipe du projet. Le golden repo vise Autopilot sans réglage de nœuds ; la garantie x86 se vérifie sur GKE au premier apply.
- `secrets` sur `gcp` : `existing-secret` est ouvert, à fermer par l'équipe du projet. Le README du golden repo interdit de déployer sur un cluster qui a déjà un Secret de ce nom ; le test de la condition 3 de l'ADR-007 tranche.
- `secrets` sur `gcp` : `secret-region` est ouvert, à fermer par l'équipe du projet. Le golden repo crée chaque secret en réplication utilisateur dans la région du cluster ; un secret global ne change pas le rendu.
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
