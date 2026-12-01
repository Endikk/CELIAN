# ADR-017. Le scanner de secrets est Betterleaks 1.10.1 (branche v1), avec Kingfisher 2.20.0 en repli, sous conditions et avec une dérogation datée aux principes V et VI

| Champ | Valeur |
| --- | --- |
| Statut | accepté |
| Date | 2026-12-01 |
| Auteur | [ARCHI] |
| Décideur | DSI, par délégation de Lucas (GATE 1) : décision du 2026-12-01 sur BENCH-015, après relecture de [SECU] et de [FINOPS] ; acceptation par la fusion de la PR de cet ADR |
| BENCH lié | [BENCH-015](../benchmarks/BENCH-015-scanners-secrets.md) |
| Remplace | aucun ADR. Remplace gitleaks 8.30.1, entré à la phase 0 sans benchmark (R-40) |

## Contexte et problème

Le principe IX veut une détection de secrets en local (pre-commit) et en CI sur tout l'historique, dans CELIAN comme dans chaque projet généré. gitleaks 8.30.1 la tient aujourd'hui. Depuis le 2026-05-21, son README annonce qu'il est « feature complete » et que les prochaines releases ne seront que des correctifs de sécurité. Le principe VI range « projet archivé ou en maintenance » parmi les critères éliminatoires, et le critère « aucune release depuis 12 mois » tombe le 2027-03-21. R-40, ouvert le 2026-11-25, suit ce point. Lucas a demandé le 2026-11-25 un benchmark d'au moins quatre scanners avant la mise en template.

[BENCH-015](../benchmarks/BENCH-015-scanners-secrets.md) a mesuré gitleaks (témoin, éliminé), Betterleaks, TruffleHog et Kingfisher le 2026-12-01, hors ligne, sur un corpus de 14 faux secrets, sur l'historique de CELIAN et sur la commande de pre-commit de chaque outil. Il a laissé à [ARCHI] la dérogation au principe V et la forme de la distribution. L'[ADR-016](ADR-016-images-sans-date.md) pèse sur la distribution : Renovate ne date pas les images de ghcr.io, où vivent Betterleaks et Kingfisher.

## Options considérées

| Option | Score BENCH (sur 100) | Verdict | Raison principale |
| --- | --- | --- | --- |
| Betterleaks 1.10.1, branche v1 | 72 | retenue, contre le classement de la grille | 14 secrets sur 14 hors ligne ; ligne de commande compatible avec gitleaks ; MIT ; `--validation` à activer explicitement ; le pilote `textconv` d'un dépôt scanné ne s'exécute pas (BENCH-015, 4.5) |
| Kingfisher 2.20.0 | 74 | repli | 12 sur 14 ; Apache-2.0 ; attestation SLSA vérifiable par `gh attestation verify` ; validation en ligne active par défaut, à couper par `--no-validate` |
| TruffleHog 3.100.1 | 76 | écartée | 10 sur 14 hors ligne ; hook livré qui ne bloque que les secrets confirmés en ligne ; AGPL-3.0 avec accord de contribution ; exécute le pilote `textconv` en mode indexé |
| gitleaks 8.30.1 | éliminée, note indicative 72 | éliminée | maintenance annoncée par son auteur (principe VI) |

Pourquoi le DSI s'écarte de la grille. La grille donne TruffleHog 76, Kingfisher 74, Betterleaks 72, et BENCH-015 le dit lui-même (section 7) : l'écart est de quatre points, il tient au seul critère de maturité (15 points, 5 sur 5 pour TruffleHog, 2 sur 5 pour les deux autres), et un cran de maturité pour Kingfisher suffit à inverser le haut du classement. La grille n'a pas de critère de détection : la détection n'y entre que dans la note d'expérience dev, 10 points de jugement. Or c'est la fonction du scanner. Hors ligne, TruffleHog manque 4 secrets sur 14, dont la clé PEM, le JWT et la clé Google. La vérification en ligne, qui compenserait, n'est pas admissible dans un hook de commit : elle envoie le secret au fournisseur pendant le commit. Son hook livré (`--results=verified`) ne bloque d'ailleurs que les secrets que le fournisseur confirme : un faux secret, un secret révoqué ou un format sans vérificateur passe. Il est enfin sous AGPL-3.0, et CONTRIBUTING.md demande de signer un accord de contribution avant toute contribution (lu le 2026-12-01). Betterleaks trouve 14 sur 14, reprend les options de gitleaks et son format JSON : la migration est la plus simple. Le prix est la maturité (dépôt du 2026-02-03), que les conditions 1, 7 et 9 encadrent.

Grille, mesures et sources : [BENCH-015](../benchmarks/BENCH-015-scanners-secrets.md).

## Décision

Le hook pre-commit et le job `secrets (full history)` de CELIAN et du projet généré passent de gitleaks à Betterleaks 1.10.1, sur la branche v1, tout le scan restant hors ligne. Kingfisher 2.20.0 est le repli, sous les mêmes conditions. TruffleHog est écartée. gitleaks reste en place jusqu'à la fusion de la PR qui le remplace (condition 7).

Portée. Le scanner est un outil du dépôt, identique sur `local` et `gcp` : il ne tourne pas dans le cluster, et la spec n'en nomme aucun (principe II). Hors décision : la révocation et la cartographie des droits d'un secret trouvé, le scan des images (Trivy), la réécriture d'historique, les scanners SaaS, et la migration vers Betterleaks 2, qui fera l'objet d'une révision de cet ADR.

Le repli s'active sur décision du DSI, quand Betterleaks touche un critère éliminatoire du principe VI (archivé, en maintenance, aucune release depuis 12 mois) ou quand un avis de sécurité de gravité haute reste sans correctif publié. L'activation passe par une PR et par la condition 1.

### Conditions

La décision ne vaut qu'avec elles. Chaque contrôle entre dans la matrice de validation (principe I), et [QA] attribue les identifiants qui manquent.

1. Dérogation datée aux principes V (éditeur unique) et VI (maturité 2 sur 5), décrite dans la section « Dérogations ». Elle est levée à la sortie de la 2.0.0 stable ou si le repli est activé. Ces deux événements ouvrent chacun une révision de cet ADR, qui juge à nouveau V et VI sur l'outil alors en place : Kingfisher a la même gouvernance et sept mois d'existence, il ne bénéficie pas de la dérogation de Betterleaks par défaut. Porteur : le DSI.
2. Version minimale 1.10.0, pour l'avis GHSA-93cv-92xc-php5 : exécution de commande par `textconv`, gravité haute, corrigé en 1.10.0 le 2026-11-04, avis publié le 2026-11-18. Le script du benchmark porte maintenant un test `textconv`, repli compris : `STEPS=textconv tests/bench/bench-015-secret-scanners.sh <dossier vide>`. Il sort en 5 si un outil exécute le pilote d'un dépôt scanné, en 6 si le contrôle de Git n'exécute pas le pilote lui-même. Résultat du 2026-12-01 : Betterleaks 1.10.1 et Kingfisher 2.20.0 ne l'exécutent ni en mode historique ni en mode indexé (BENCH-015, 4.5). Ajout d'[ARCHI] : un contrôle statique refuse une version de Betterleaks inférieure à 1.10.0 dans `install.sh` et dans le hook. Porteurs : [DEV] et [SECU].
3. Aucune validation en ligne, jamais. Le test de garde, écrit dans la PR de remplacement, refuse dans le hook, le workflow, `install.sh` et tout script : pour Betterleaks 1.10.1, `--validation` et la sous-commande `validate` ; pour la 2.0.0-rc.16, `--validate`, `-v`, `--analyze`, `-a` ; la variable `BETTERLEAKS_VALIDATE` à `true`, et `BETTERLEAKS_ANALYZE` ; pour le repli, toute commande `scan` sans `--no-validate`. La variable est documentée par l'aide de la 2.0.0-rc.16 et pas par celle de la 1.10.1 (aides lues le 2026-12-01) : le test la refuse dans les deux cas, puisque la migration vers la v2 l'activerait. Porteurs : [DEV] et [SECU].
4. Distribution vérifiée avant usage, par somme et par signature. Betterleaks : `checksums.txt` et son bundle `checksums.txt.sigstore.json`, vérifiés par `cosign verify-blob --bundle` avec `--certificate-identity` et `--certificate-oidc-issuer` (page de Sigstore lue le 2026-12-01). L'identité se lit dans le certificat du bundle ; pour la 1.10.1, le certificat porte l'identité `https://github.com/betterleaks/betterleaks/.github/workflows/release.yml@refs/tags/v1.10.1` et l'émetteur `https://token.actions.githubusercontent.com` (lus le 2026-12-01 avec `openssl`, la signature n'ayant pas encore été vérifiée : `cosign` n'est pas installé sur le poste). L'identité change avec la balise de chaque release. `cosign` entre dans `install.sh` avec sa propre somme. Kingfisher : `gh attestation verify`, avec le dépôt, le workflow de signature et la balise, comme dans le script du benchmark. Jamais le hook `kingfisher-auto`, qui télécharge par `curl` sans somme (BENCH-015, 5.5). Porteurs : [DEV] et [SECU].
5. Binaire, pas image. `install.sh` porte une constante de version précédée du commentaire `# renovate: datasource=github-releases depName=betterleaks/betterleaks` et les lignes de `SHA256SUMS`, comme Trivy et OpenTofu, plutôt que l'image de ghcr.io, qui tomberait sous l'approbation manuelle de l'ADR-016. Même forme pour Kingfisher (`mongodb/kingfisher`). Le délai de 7 jours du principe VI s'applique : Betterleaks 1.10.1 date du 2026-11-12, Kingfisher 2.20.0 du 2026-11-22. Le hook appelle de préférence le binaire vérifié, sans compiler de module au poste (question 1). Porteur : [DEV].
6. Exceptions par chemin et par règle, jamais globales. L'historique de CELIAN donne 12 faux positifs avec Betterleaks 1.10.1, dans 5 fichiers de tests, sous les règles `generic-password` et `generic-credential-uri` (BENCH-015, M4). Chaque exception nomme un chemin et une règle. [SECU] relit la liste. Le test du corpus tourne avec cette liste active : le corpus de 14 positifs reste entièrement trouvé. Le format du fichier se lit dans la documentation de Betterleaks au moment de la PR. Porteurs : [DEV], relu par [SECU].
7. gitleaks reste en place jusqu'à la fusion du remplaçant. R-40 est mis à jour par la PR de cet ADR : décision prise, remplacement à faire. Relecture des avis de sécurité de Betterleaks et de Kingfisher au 2027-03-01, avant la date limite du 2027-03-21. Porteurs : [SECU] et le DSI.
8. Entrée datée au catalogue (principe IV), dans `catalog/secret-scanner.yaml`, écrite par cette PR avec ses points ouverts (section « Entrée au catalogue »). Porteur : le DSI.
9. Régression possible en v2. Betterleaks 2.0.0-rc.16 manque l'URL Postgres avec mot de passe, que la 1.10.1 trouve (13 sur 14, BENCH-015, M1). Le passage à la v2 se fait après un nouveau benchmark du corpus complet, et la ligne de commande change (condition 3). Porteurs : [BENCH] et [DEV].

## Conséquences

### Positives

- 14 secrets sur 14 trouvés hors ligne, secret d'historique seul compris. Un test de détection du projet généré reprend ce corpus.
- Migration la plus courte : mêmes options et même format JSON que gitleaks. Scan de l'historique de CELIAN en 0,49 s médian, hook en 0,07 s (BENCH-015).
- Aucun secret ne part chez un tiers : validation absente par construction, et gardée par un test.
- Le pilote `textconv` d'un dépôt scanné ne s'exécute pas, ce que gitleaks fait encore, en historique comme en mode indexé.
- Binaire vérifié par signature avant d'être installé : le même niveau que Trivy.

### Négatives

- Éditeur unique et maturité faible : dépôt créé le 2026-02-03, 22 releases stables depuis le 2025-12-01, mainteneur principal unique (299 commits d'un seul compte). D'où la dérogation et le repli.
- La v2 change la ligne de commande et perd une détection : une migration à prévoir (condition 9). Seize préversions en deux mois : la branche v1 peut cesser d'être maintenue quand la v2 sortira, ce qui activerait le repli.
- 12 faux positifs à mettre en exceptions, relues par [SECU].
- `cosign` entre dans les outils de `install.sh`, avec sa somme et son suivi.
- Sources non lues : aucune relecture de la gouvernance de Betterleaks et de Kingfisher dans les listes des fondations (BENCH-015, section 7). Signature de Betterleaks non vérifiée avant la PR de remplacement.
- Mesures d'un seul poste, arm64, sur un historique de 3,8 Mo (BENCH-015, section 8). R-40 reste ouvert jusqu'à la fusion du remplaçant.

### Effet sur les cibles hors MVP

Le scanner tourne dans le dépôt, sans lien avec un cloud : AWS, Azure ou l'on-prem ne le changent pas.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté sous réserve | Le corpus, la garde de validation et le test `textconv` entrent dans la matrice avec la PR de remplacement ; d'ici là, gitleaks tourne |
| II. Spec abstraite, catalogue concret | sans objet | Le scanner est un outil du dépôt, la spec ne le nomme pas |
| III. L'entretien choisit le mode d'hébergement, open source ailleurs | sans objet | Aucun hébergement : l'outil tourne sur le poste et en CI, gratuit et sous licence libre |
| IV. Catalogue traçable | respecté sous réserve | L'entrée porte licence, gouvernance, statut, date et sources ; ses points ouverts la gardent hors de tout blueprint tant que gitleaks n'est pas remplacé |
| V. Gouvernance ouverte d'abord | dérogation | Aucun des quatre scanners n'est porté par une fondation (à confirmer par [SECU]) ; la décision a un éditeur unique |
| VI. Récent mais éprouvé | dérogation | Aucun critère éliminatoire touché (MIT, dépôt actif, release du 2026-11-12), mais la maturité vaut 2 sur 5 : dépôt de dix mois |
| VII. Une commande pour démarrer | respecté | Le binaire s'installe par `install.sh`, sans étape manuelle de plus |
| VIII. Aucun fait de mémoire | respecté | Faits relus et datés au 2026-12-01 ; sont signalés comme non vérifiés : la signature du bundle, la variable `BETTERLEAKS_VALIDATE` en 1.10.1, le format du fichier d'exceptions |
| IX. Aucun secret dans le dépôt | respecté | Le principe est le motif de l'ADR : 14 sur 14 hors ligne, historique complet, validation interdite |
| X. Aucune dépense cloud sans accord | sans objet | Aucune ressource cloud |

### Dérogations

Une dérogation, décidée par le DSI le 2026-12-01 par délégation de Lucas, aux deux principes à la fois.

| Principe | Écart | Justification | Durée | Condition de levée |
| --- | --- | --- | --- | --- |
| V. Gouvernance ouverte d'abord | Betterleaks est à éditeur unique, sans fondation ni second soutien. Kingfisher, le repli, aussi | BENCH-015 le justifie par la détection (14 sur 14), la compatibilité avec gitleaks, la licence MIT et l'absence d'option fondée sur une fondation : aucun des scanners étudiés n'en a. Contrepoids : l'outil tourne en local et en CI, sans donnée client, et se remplace en changeant une ligne du hook et une du workflow | Du 2026-12-01 à la levée | Sortie de Betterleaks 2.0.0 stable, ou activation du repli. L'un et l'autre ouvrent une révision de l'ADR |
| VI. Récent mais éprouvé | Maturité de 2 sur 5 : dépôt créé le 2026-02-03, dix mois, v1 comme version stable, v2 encore en préversion | Moteur hérité de gitleaks, 22 releases stables depuis le 2025-12-01, aucun critère éliminatoire touché. TruffleHog, seule option à 5 sur 5, manque 4 secrets sur 14 hors ligne et envoie le secret au fournisseur dans son hook livré | Du 2026-12-01 à la levée | Idem. À défaut, relecture des avis au 2027-03-01 |

## Entrée au catalogue

Brique : `secret-scanner`, déclarée par la cible (`declared_by: target`) : la spec ne la nomme jamais. Le nom et ce champ restent provisoires jusqu'au schéma de spec de la phase 3, comme pour les autres entrées. L'entrée est écrite dans `catalog/secret-scanner.yaml`. Les deux cibles portent le même outil : sur `gcp`, l'outil reste un composant libre (`oss`), non proposé par l'entretien et non couvert par la matrice avant la PR de remplacement.

| Cible | Service | Type | Licence | Gouvernance | Statut | Vérifié le | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `local` | Betterleaks 1.10.1, binaire de la release | `oss` | MIT | Éditeur unique : Aikido (sponsor) ; organisation GitHub dédiée | actif | 2026-12-01 | <https://github.com/betterleaks/betterleaks> |
| `gcp` | Betterleaks 1.10.1, binaire de la release | `oss` | MIT | Éditeur unique : Aikido (sponsor) ; organisation GitHub dédiée | actif | 2026-12-01 | <https://github.com/betterleaks/betterleaks/releases/tag/v1.10.1> |

## Condition de révision

- Betterleaks 2.0.0 stable : révision, nouveau benchmark du corpus (condition 9).
- Betterleaks archivé, en maintenance, ou sans release depuis 12 mois : activation du repli.
- Un avis de gravité haute sans correctif publié, sur Betterleaks ou sur Kingfisher.
- Une fondation reprenant un des scanners, ou un scanner porté par une fondation au corpus de BENCH-015 : nouvelle comparaison.
- Relecture des avis au 2027-03-01 ; au plus tard le 2027-03-21, la date de R-40 pour gitleaks.

### Questions ouvertes

1. Forme du hook de pre-commit. Betterleaks publie un `.pre-commit-hooks.yaml` en `language: golang`, qui compile le module au poste (BENCH-015, 5.7). Un hook `repo: local` en `language: system` appellerait le binaire vérifié de `install.sh` et tiendrait la condition 4. Avis d'[ARCHI] : le second, à confirmer par [DEV] et [SECU] dans la PR de remplacement.
2. Statut du repli. Si le repli s'active, la dérogation de cet ADR ne lui est pas acquise (condition 1). [SECU] peut préférer garder Kingfisher dès maintenant en second scan : ce n'est pas décidé ici.

## Complément du 2026-12-01

Condition 4, précisée par le DSI : la signature de `checksums.txt` se vérifie à l'épinglage, sur les fichiers rangés dans le dépôt, et la somme de l'archive se vérifie à l'usage, à chaque run (`install.sh`, `verify-betterleaks-signature.sh`, S37 ; écarts ESC-3 de `specs/001-golden-repo-saas-b2b/tasks.md`).

## Sources

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| [BENCH-015](../benchmarks/BENCH-015-scanners-secrets.md), sections 3 à 8 | 2026-12-01 | Notes, mesures, M1 à M6, sensibilité, limites ; les sources S1 à S25 du rapport |
| [BENCH-015](../benchmarks/BENCH-015-scanners-secrets.md), section 4.5 | 2026-12-01 | Résultat du test `textconv` par outil et par mode |
| <https://github.com/betterleaks/betterleaks/security/advisories/GHSA-93cv-92xc-php5> | 2026-12-01 | Avis haut du 2026-11-18, corrigé en 1.10.0 (reprise de S23) |
| API GitHub, `repos/betterleaks/betterleaks/releases` et `repos/mongodb/kingfisher/releases/latest` | 2026-12-01 | 1.10.1 du 2026-11-12 (dernière stable), 1.10.0 du 2026-11-04 ; Kingfisher 2.20.0 du 2026-11-22 |
| Release `v1.10.1` de Betterleaks : `checksums.txt` et `checksums.txt.sigstore.json` | 2026-12-01 | Sommes des archives ; certificat du bundle : identité du workflow de release à la balise `v1.10.1`, émetteur `https://token.actions.githubusercontent.com` |
| <https://docs.sigstore.dev/cosign/verifying/verify/> | 2026-12-01 | `cosign verify-blob <fichier> --bundle <bundle> --certificate-identity=... --certificate-oidc-issuer=...` ; pour un blob, le bundle ou la signature et le certificat |
| `betterleaks git --help` 1.10.1 et 2.0.0-rc.16, `kingfisher scan --help` 2.20.0 | 2026-12-01 | `--validation` et sous-commande `validate` en 1.10.1 ; `--validate`, `-v`, `--analyze`, `-a`, `$BETTERLEAKS_VALIDATE`, `$BETTERLEAKS_ANALYZE` en 2.0.0-rc.16 ; `--no-validate` de Kingfisher |
| <https://github.com/trufflesecurity/trufflehog/blob/main/CONTRIBUTING.md> (API GitHub) | 2026-12-01 | Accord de contribution à signer avant toute contribution |
| `golden/saas-b2b/tests/tools/install.sh`, `golden/saas-b2b/.github/workflows/secrets.yml`, `.pre-commit-config.yaml` | 2026-12-01 | Modèle de distribution par somme et commentaire Renovate ; points où gitleaks est câblé |
| [ADR-016](ADR-016-images-sans-date.md) | 2026-12-01 | Renovate ne date pas ghcr.io ; approbation manuelle des images de ce registre |
