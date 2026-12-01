# ADR-018. L'API s'exécute sur `aspnet:<version>-noble-chiseled`, sans `extra`, figée par condensat, sous conditions

| Champ | Valeur |
| --- | --- |
| Statut | accepté |
| Date | 2026-12-01 |
| Auteur | [ARCHI] |
| Décideur | DSI, par délégation de Lucas (GATE 1) : décision du 2026-12-01 sur BENCH-016, après relecture ; acceptation par la fusion de la PR de cet ADR |
| BENCH lié | [BENCH-016](../benchmarks/BENCH-016-image-aspnet.md) |
| Remplace | aucun |

## Contexte et problème

L'étape `runtime` de `golden/saas-b2b/src/Api/Dockerfile` part de `mcr.microsoft.com/dotnet/aspnet:10.0.15` sur Ubuntu 24.04, figée par condensat (FR-008). Le scan de l'étape 18 (PR #90) relève 108 composants dans l'image de l'API, dont 97 paquets deb. `ROADMAP.md` prévoyait un benchmark et un ADR pour une image chiseled. La même image sert le cluster kind du PC et GKE.

Les contraintes. FR-021 scanne toute image construite, avec un seuil HIGH. Le pod tourne sous le profil `restricted`, avec `readOnlyRootFilesystem`, l'UID 1654, un `emptyDir` sur `/tmp` et des sondes `httpGet`. L'API est compilée en mode invariant (`InvariantGlobalization` à `true` dans `src/Directory.Build.props`) et n'emploie aucun fuseau horaire (BENCH-016, section 1). L'[ADR-016](ADR-016-images-sans-date.md) règle la montée des images de mcr.microsoft.com, que Renovate ne date pas : Lucas les approuve sur le tableau de bord, et un condensat posé à la main se date dans `dotnet/versions`.

[BENCH-016](../benchmarks/BENCH-016-image-aspnet.md) a comparé quatre variantes de `aspnet` en 10.0.15 le 2026-12-01 : Ubuntu complet, `noble-chiseled`, `noble-chiseled-extra` et `azurelinux3.0-distroless`. Il a mesuré le démarrage, la mémoire, la taille, les vulnérabilités, les composants et le contenu du système de fichiers, sur kind, avec la base et le cache. Il laisse à [ARCHI] le barème de sécurité, que la grille a écrit après la première série.

## Options considérées

| Option | Score BENCH (sur 100) | Verdict | Raison principale |
| --- | --- | --- | --- |
| `noble-chiseled` (O2) | 85 | retenue, contre le classement de la grille | 108 composants passent à 19, 97 paquets deb à 8, 292 Mo à 136 Mo sur le moteur ; ni shell ni gestionnaire de paquets ; mêmes sondes en 200 |
| `aspnet:10.0.15` Ubuntu (O1) | 87 | écartée | Statu quo, à 2 points : plus ancien et avec un shell, mais 40 résultats de scan et 97 paquets deb |
| `noble-chiseled-extra` (O3) | 82 | écartée | Ajoute ICU et tzdata dont l'API n'a pas besoin : 38 Mo et un résultat de plus |
| `azurelinux3.0-distroless` (O4) | 76 | écartée | Gouvernance et maturité plus faibles ; version 3.0 sans date de fin publiée ; licences non lues par Trivy |

Pourquoi le DSI s'écarte de la grille. L'écart de deux points entre O1 et O2 tient à deux notes de jugement, et BENCH-016 le dit (section 7) : le barème de sécurité, écrit après la lecture de la série 1, et la maturité d'O2. Avec un cran de plus sur l'un des deux, O2 égale ou dépasse O1. La grille ne paie pas la surface d'attaque, parce que ses seuils d'empreinte sont absolus et qu'aucune option n'en franchit un. Le chiseled réduit pourtant ce qui compte pour une image qui sert deux cibles pendant des années : 108 composants passent à 19, 97 paquets deb à 8 (89 retirés), l'image de 292 Mo à 136 Mo, et il n'y a plus ni shell ni gestionnaire de paquets. Les 8 résultats restants (`libc6`, `openssl`) sont aussi dans l'image Ubuntu, aucun n'est HIGH ni critique. L'API est déjà en `InvariantGlobalization=true`, et les images chiseled n'ont ni ICU ni tzdata (BENCH-016, S2, `image-variants.md`, lu le 2026-12-01) : rien de ce qu'elles retirent ne sert.

Grille, mesures et sources : [BENCH-016](../benchmarks/BENCH-016-image-aspnet.md).

## Décision

L'étape `runtime` de l'API part de `mcr.microsoft.com/dotnet/aspnet:<version>-noble-chiseled`, sans `extra`, désignée par tag et par condensat. Pour 10.0.15 : `mcr.microsoft.com/dotnet/aspnet:10.0.15-noble-chiseled@sha256:bcdfe6b8e923ad3d05f01dfa805ab97c99d742823ce030856002a6db38122712`. Les commandes de l'étape s'écrivent en forme `exec` : l'image n'a pas de shell.

Portée. L'image d'exécution de l'API, sur `local` et sur `gcp`, sans code propre à une cible. Hors décision : l'image de construction (SDK), l'image du front, les images tierces du cluster, la signature des images (ENF-03, condition 5), AOT natif, et la variante `-extra`, qui demande un ADR (condition 1).

### Conditions

La décision ne vaut qu'avec elles. Chaque contrôle entre dans la matrice de validation (principe I) ; les identifiants sont ceux du plan, et [QA] attribue ceux qui manquent.

1. Globalisation et fuseaux horaires gardés. Un contrôle statique refuse un `InvariantGlobalization` qui ne vaut plus `true`, et tout `TimeZoneInfo` dans `src/`, parce que l'image n'a ni ICU ni tzdata. Passer à la variante `-extra` exige un ADR. Porteur : [DEV]. Contrôle : un cas d'échec pour chacune des deux règles.
2. Débogage sans shell. La procédure par `kubectl debug` s'écrit au README du projet généré et s'essaie une fois sur kind. Le conteneur éphémère respecte le profil `restricted` (`--profile=restricted`, qui convient à la politique `restricted` des Pod Security Standards, page lue le 2026-12-01). Le droit RBAC nécessaire, une requête `update` sur `pods/ephemeralcontainers` (même page), reste à vérifier sur GKE : c'est un écart, noté dans `tasks.md`. Porteurs : [DEV] et [DOC] ; [OPS] pour GKE. Contrôle : S18 vert sur le README.
3. Condensat figé à l'écriture et daté (ADR-016). Le condensat de la décision est entré dans `dotnet/versions` le 2026-11-24 à 19:43:27 UTC (commit `482691fd`, absent du commit précédent `dada162e`, présent le 2026-11-30). Il atteint les 7 jours du principe VI le 2026-12-01 à 19:43 UTC. Le commentaire du Dockerfile porte cette date et sa source. Porteur : [DEV].
4. Renovate garde le suffixe. Une montée de tag propose `10.0.16-noble-chiseled`, jamais `10.0.16` ni une autre variante. Renovate lit le texte après le premier tiret comme un indicateur de compatibilité, et le cas `noble-chiseled` n'est pas dans sa page (BENCH-016, S22) : [DEV] le vérifie sur la configuration du dépôt avant la fusion du Dockerfile. Les montées restent sur l'approbation de Lucas (ADR-016). Porteur : [DEV]. Contrôle : S23.
5. ENF-03. La base est signée par Notary Project, pas par cosign (BENCH-016, S8). Kyverno sait vérifier les signatures Notary par `verifyImages` de type `Notary` (page de Kyverno lue le 2026-12-01), mais la chaîne de confiance de Microsoft n'a pas été lue. La politique de la phase 4 doit donc vérifier la base avec Notary : une politique cosign ne la validerait pas. L'image construite par le projet n'est pas signée par Microsoft ; sa signature relève d'ENF-03 et de la phase 4. Porteurs : [SECU] et [OPS].
6. `ROADMAP.md` corrige « 97 paquets » : le chiseled en retire 89 sur 97, les 8 autres y restent. Fait par la PR de cet ADR. Porteur : le DSI.
7. Mesure à refaire sur secteur et en amd64. BENCH-016 a mesuré sur batterie (32 % puis 5 %), en arm64. Les tailles et les vulnérabilités amd64 se lisent dans le job `scan-images` de la CI après le passage du Dockerfile, et le démarrage se relit sur secteur. Porteurs : [BENCH] et [DEV].
8. Aucune nouvelle dérogation au principe V. L'image actuelle a déjà un éditeur unique : le chiseled ne l'aggrave pas (Canonical apporte les tranches de paquets, `chisel-releases`). Porteur : le DSI.

## Conséquences

### Positives

- 19 composants au lieu de 108, 8 paquets deb au lieu de 97, 8 résultats de scan au lieu de 40 sur la base du 2026-12-01 07:10 UTC, aucun HIGH ni critique.
- Image de 136 Mo au lieu de 292 Mo sur le moteur ; base compressée de 57 Mo au lieu de 104 Mo en amd64.
- Ni shell ni gestionnaire de paquets : un attaquant qui prend le conteneur n'a plus d'outils sous la main.
- Démarrage de 1,6 s et mémoire au repos comparables à l'image actuelle : pods Ready sans redémarrage et sondes en 200, 16 pods sur 16, sous `restricted`, `readOnlyRootFilesystem` et l'UID 1654.
- Le Dockerfile ne change que par sa ligne `FROM` : `USER $APP_UID` et l'`ENTRYPOINT` en forme `exec` suffisent.

### Négatives

- Plus de `kubectl exec` dans le pod de l'API : le débogage passe par un conteneur éphémère, et son droit RBAC sur GKE n'est pas vérifié (condition 2).
- Ni ICU ni tzdata : l'API ne doit jamais en dépendre, d'où la condition 1. Un besoin futur de fuseaux ou de cultures exige un ADR pour `-extra`.
- Dépendance aux tranches de paquets de Canonical, en plus de l'image de Microsoft. Le chiseled est documenté depuis le 2023-10-31 seulement (BENCH-016, S26).
- Le comptage de vulnérabilités bouge avec la base de Trivy : 0 à la base du 2026-11-30, 8 à celle du 2026-12-01 pour cette image (BENCH-016, 4.4).
- ENF-03 reste à tenir par une politique Notary, non essayée (condition 5).
- Mesures d'un seul poste, arm64, sur batterie (condition 7). Le barème de sécurité a été écrit après la série 1, et la relecture de [SECU] vient après la fusion, par lot (CLAUDE.md, « Rythme de livraison »).

### Effet sur les cibles hors MVP

La porte reste ouverte : l'image existe en amd64 et en arm64, sans code propre à un cloud. Une cible AWS ou Azure garderait la même image.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | Les contrôles de la condition 1, S01, S18, S23 et la matrice sur kind couvrent le changement |
| II. Spec abstraite, catalogue concret | sans objet | L'image est un détail du Dockerfile, la spec ne la nomme pas |
| III. L'entretien choisit le mode d'hébergement, open source ailleurs | sans objet | L'image est la même sur `local` et `gcp` |
| IV. Catalogue traçable | à compléter | BENCH-016 demande une entrée pour l'image d'exécution de l'API, qui n'est pas écrite par cette PR (voir « Ce que l'ADR change ailleurs ») |
| V. Gouvernance ouverte d'abord | respecté, sans nouvelle dérogation | Éditeur unique, comme l'image actuelle. La gouvernance vaut 3 sur 5 pour O1 et pour O2 (BENCH-016, 5.2) ; le critère qui l'emporte est la sécurité |
| VI. Récent mais éprouvé | respecté | Aucun critère éliminatoire touché ; chiseled documenté depuis le 2023-10-31, 10.0.15 publiée le 2026-11-10 ; condensat de 7 jours le 2026-12-01 à 19:43 UTC (condition 3) |
| VII. Une commande pour démarrer | respecté | Aucun prérequis ni commande nouvelle, l'image se construit comme avant |
| VIII. Aucun fait de mémoire | respecté | Faits renvoyés à BENCH-016, au commit de `dotnet/versions` et aux pages lues le 2026-12-01 ; non vérifiés : le droit RBAC sur GKE, la chaîne Notary de Microsoft, le suffixe de Renovate |
| IX. Aucun secret dans le dépôt | sans objet | Aucun secret dans l'image |
| X. Aucune dépense cloud sans accord | sans objet | Aucune ressource cloud |

### Dérogations

Aucune.

## Condition de révision

- Besoin d'ICU ou de tzdata dans l'API : ADR pour `-extra`.
- .NET 10.0.16 ou un condensat neuf : relecture des condensats dans `dotnet/versions` et de la base de Trivy (BENCH-016, section 7).
- Variante chiseled archivée, ou `chisel-releases` archivé ou sans release depuis 12 mois (principe VI).
- Un avis HIGH ou critique sur un des 19 composants, sans correctif publié.
- Mesure sur secteur et en amd64 qui contredit BENCH-016 (condition 7).

## Sources

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| [BENCH-016](../benchmarks/BENCH-016-image-aspnet.md), sections 3 à 8 | 2026-12-01 | Notes, mesures M1 à M8, sensibilité, limites ; sources S1 à S26 du rapport |
| <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/image-variants.md> (BENCH-016, S2) | 2026-12-01 | Chiseled sans ICU ni tzdata par défaut ; variante `extra` |
| <https://github.com/dotnet/dotnet-docker/blob/5ed61a0dd1427bd0c260af493f45e6f0d074b402/documentation/image-signatures.md> (BENCH-016, S8) | 2026-12-01 | Images signées par Notary Project |
| API GitHub, `repos/dotnet/versions`, historique et contenu de `build-info/docker/image-info.dotnet-dotnet-docker-main.json` | 2026-12-01 | Condensat `sha256:bcdfe6b8…2712` absent du commit `dada162e`, présent à `482691fd` du 2026-11-24 19:43:27 UTC et à `43cfbeff` du 2026-11-30 |
| Registre `mcr.microsoft.com/dotnet/aspnet`, `docker buildx imagetools inspect` du tag `10.0.15-noble-chiseled` | 2026-12-01 | Le tag désigne `sha256:bcdfe6b8e923ad3d05f01dfa805ab97c99d742823ce030856002a6db38122712` à 12:19 UTC |
| <https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/> | 2026-12-01 | `kubectl debug -it <pod> --image=<image> --target=<conteneur>` ; profil `restricted` compatible avec la politique `restricted` ; `update` sur `pods/ephemeralcontainers` ; `kubectl exec` échoue sans shell |
| <https://release-1-18-0.kyverno.io/docs/policy-types/cluster-policy/verify-images/notary/> | 2026-12-01 | `verifyImages` de type `Notary`, vérification des signatures des images correspondantes |
| [ADR-016](ADR-016-images-sans-date.md) | 2026-12-01 | Montée des images de mcr.microsoft.com sur approbation de Lucas ; date lue dans `dotnet/versions` |

## Ce que l'ADR change ailleurs

Aucun de ces fichiers n'est modifié par cet ADR, sauf `ROADMAP.md`. Chaque changement passe par sa PR.

- `golden/saas-b2b/src/Api/Dockerfile`, `golden/saas-b2b/policy/image_digests_test.rego` (constante `runtime`, S01) et les règles de Renovate : PR `feat/golden-api-chiseled`.
- README du projet généré : la procédure `kubectl debug` (condition 2), par la même PR.
- `specs/001-golden-repo-saas-b2b/research.md`, relevé RS-18 : le condensat et sa date.
- Catalogue : entrée de l'image d'exécution de l'API, avec licence, gouvernance, statut, date et source (principe IV). Non écrite ici : le schéma demande un type et une licence que BENCH-016 ne tranche pas pour un ensemble de paquets Ubuntu. À confirmer par le DSI.
