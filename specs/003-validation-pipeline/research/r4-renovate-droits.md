# Renovate sur un dépôt GitHub public : droits, données, coût

Date de lecture de toutes les sources : 2026-12-03.
Recherche en lecture seule (WebSearch et WebFetch). Aucune connexion, aucune installation.
Quand une source ne dit pas une chose, la ligne l'écrit : « non trouvé ».

## Sources principales

| Réf | URL | Ce que la page couvre |
| --- | --- | --- |
| S1 | <https://docs.renovatebot.com/security-and-permissions/> | Permissions de l'app hébergée Mend, raisons, traitement des données (docs citées en version 45.14.1, aucune date affichée) |
| S2 | <https://docs.renovatebot.com/modules/platform/github/> | Tableaux de permissions de l'app auto-hébergée et du jeton à grain fin, règle pour `.github/workflows` |
| S3 | <https://github.com/apps/renovate> | Page de l'app sur GitHub : gratuite, éditée par Mend, aucune liste de permissions |
| S4 | <https://docs.mend.io/renovate/latest/set-up-mend-renovate-self-hosted-app-for-github> | Permissions de l'app auto-hébergée créée par le propriétaire |
| S5 | <https://github.com/renovatebot/github-action> | Action officielle : types de jeton, GITHUB_TOKEN, coût |
| S6 | <https://docs.github.com/en/apps/creating-github-apps/setting-up-a-github-app/choosing-permissions-for-a-github-app> | Permission Workflows et Contents |
| S7 | <https://docs.github.com/en/apps/using-github-apps/installing-a-github-app-from-a-third-party> | Choix d'accès aux dépôts à l'installation, qui peut installer |
| S8 | <https://docs.github.com/en/billing/concepts/product-billing/github-actions> | Coût des runners GitHub-hosted et self-hosted sur dépôt public |
| S9 | <https://docs.renovatebot.com/key-concepts/minimum-release-age/> | Fonctionnement de `minimumReleaseAge` |
| S10 | <https://docs.renovatebot.com/key-concepts/dashboard/> | Dependency Dashboard |
| S11 | <https://www.mend.io/data-retention-and-archiving-policy/> | Durées de conservation Mend |

Non ouvert : la politique de confidentialité de Mend (<https://www.mend.io/privacy-policy/>). Elle apparaît dans les résultats de recherche, mais je ne l'ai pas lue. Tout ce qui suit sur les données vient de S1 et S11.

## 1. Permissions de l'app GitHub « Mend Renovate »

La page de l'app (S3) ne liste aucune permission. Elle indique seulement : gratuite pour les dépôts publics et privés, fournie par Mend, éditeur « mend », et un message d'accueil (« onboarding Pull Request ») dans chaque dépôt. Source : S3, 2026-12-03.

Les permissions de l'app hébergée sont dans S1, tableau « Global Permissions », 2026-12-03 :

| Permission GitHub | Niveau | Raison donnée par la source |
| --- | --- | --- |
| Dependabot alerts | lecture | créer les PR de correction de vulnérabilités |
| Administration | lecture | lire les protections de branche et assigner des équipes aux PR |
| Metadata | lecture | obligatoire pour toute app |
| Checks | lecture et écriture | lire et écrire les status checks |
| Code | lecture et écriture | lire le contenu, écrire les branches (S1 nomme la permission « Code », pas « Contents ») |
| Commit statuses | lecture et écriture | statuts des PR Renovate |
| Issues | lecture et écriture | créer le Dependency Dashboard et les issues d'avertissement de config |
| Pull requests | lecture et écriture | créer les PR de mise à jour |
| Workflows | lecture et écriture | « Explicit permission needed to update workflows » |
| Email (utilisateur) | lecture | consentement par utilisateur pour se connecter au tableau de bord de l'app |

Les permissions de l'app auto-hébergée (créée par le propriétaire) sont dans S4 et S2, 2026-12-03 :

| Permission | Niveau | Source |
| --- | --- | --- |
| Administration (dépôt) | lecture | S2, S4 |
| Checks | lecture et écriture | S2, S4 |
| Commit statuses | lecture et écriture | S2, S4 |
| Contents | lecture et écriture | S2, S4 |
| Dependabot alerts | lecture (optionnel selon S4) | S2, S4 |
| Issues | lecture et écriture | S2, S4 |
| Merge queues | lecture et écriture | S2 (seulement si le dépôt utilise une file de fusion) |
| Metadata | lecture | S2, S4 |
| Pull requests | lecture et écriture | S2, S4 |
| Workflows | lecture et écriture | S2, S4 |
| Members (organisation) | lecture | S2, S4 |

Point de vigilance : S1 et S2 ne se recouvrent pas tout à fait. S1 cite une permission « Code » en écriture pour l'app hébergée, S2 et S4 citent « Contents » pour l'app auto-hébergée. Une source plus ancienne (mirror de la version 37.71.0, citée dans un résultat de recherche, non ouverte) listait une autre liste. Cette version ne fait pas foi. Le responsable sécurité doit vérifier la liste affichée par GitHub sur la page d'installation au moment de l'installation.

## 2. Modification de `.github/workflows/`

Oui, sous une condition : la permission Workflows doit être en lecture et écriture. Source S6, 2026-12-03 : si l'app doit « access or edit Actions files in the `.github/workflows` directory », elle doit demander la permission « Workflows ».

Par option :

- App hébergée Mend : Workflows lecture et écriture (S1). Donc oui, elle peut modifier ces fichiers.
- App auto-hébergée : Workflows lecture et écriture (S2, S4). Même effet.
- Action `renovatebot/github-action` avec PAT classique : le jeton doit avoir le scope `workflow` en plus de `repo`. Sans lui, « GitHub does not allow Renovate to update workflow files » (S5, 2026-12-03 ; S2 dit la même chose).
- Action avec jeton à grain fin : Workflows en lecture et écriture (S2).

Installation sur un seul dépôt : oui, c'est possible. S7, 2026-12-03 : à l'installation, si l'app demande des permissions de dépôt, on choisit « All repositories » ou « Only select repositories », puis on sélectionne les dépôts voulus. Les propriétaires d'organisation peuvent changer ce réglage plus tard (« Repository access » dans les réglages de l'app installée, S7 mentionne aussi cette possibilité sans URL dédiée). Qui peut installer (S7) : n'importe qui sur son compte personnel ; les propriétaires d'organisation sur leur organisation ; les administrateurs de dépôt dans l'organisation propriétaire du dépôt. Le rôle « app manager » ne suffit pas.

Pour l'app hébergée Mend, les pages S1, S3 ne disent pas si l'installation peut se limiter à un dépôt : non trouvé. Le choix relève de l'écran d'installation GitHub (S7).

## 3. Données lues ou conservées par le service hébergé Mend

Source S1, 2026-12-03 (traitement des données, version 45.14.1) :

- Clonage : « the app needs to temporarily clone source code for Renovate to run ».
- Conservation du code source : « the app does not keep the source code anywhere after jobs are completed ».
- Base de données : « The app database keeps a list of dependencies and versions per repo », plus des informations de base sur les PR Renovate créées.
- Merge Confidence : « Mend anonymizes and aggregates package use and update success rates ».
- Email : lu si l'utilisateur consent à se connecter au tableau de bord (permission Email, S1).

Durées de conservation, S11, 2026-12-03 : journaux d'audit 90 jours (« Retention period is 90 days »), sauvegardes 30 jours (« Retention period is 30 days »), données de compte tant que le compte est actif. S11 ne dit rien de Renovate en particulier : non trouvé. La date de mise à jour de S11 n'est pas affichée.

Pour l'auto-hébergé : S1 et une page de Renovate (vue en extrait de recherche, non ouverte) disent que Renovate ne transmet pas de télémétrie à Mend, sauf les requêtes de badge Merge Confidence, sans identifier le dépôt ni l'utilisateur. Source à vérifier avant citation.

Le jeton de l'auto-hébergé reste chez le propriétaire, dans les secrets du dépôt : pas de tiers entre les deux.

Non trouvé : une durée de conservation propre à l'app Renovate hébergée, et la liste complète des données de la politique de confidentialité (non ouverte).

## 4. Renovate auto-hébergé avec `renovatebot/github-action`

Types de jeton, source S5, 2026-12-03 :

- GITHUB_TOKEN : la README dit qu'il « can be also used », mais que les workflows lancés sur les PR de Renovate doivent être approuvés à la main, et que le paramètre « Allow GitHub Actions to create and approve pull requests » doit être activé. Une autre version de la page dit le contraire (jeton trop restreint). Ces deux affirmations se contredisent : à ne pas retenir sans test.
- PAT classique : scope `repo` (ou `repo:public_repo` pour un dépôt public seul). S5 le présente comme « still the safer default ». Il ne faut pas le retenir comme choix par défaut pour un responsable sécurité : c'est un jeton lié à un utilisateur, avec un large périmètre (`repo`).
- PAT à grain fin : supporté, mais « some permission gaps may remain (for example, around Checks access) ». Pas de liste minimale dans S5.
- App GitHub : S5 dit qu'elle permet des permissions « even better tuned » qu'un PAT. Pas de liste minimale dans S5. Les permissions à donner sont celles de la section 1 (version auto-hébergée).

Permissions minimales recommandées : S2 (docs Renovate, 2026-12-03) donne la liste du jeton à grain fin : Members (organisation, lecture), Commit statuses, Contents, Dependabot alerts (lecture), Issues, Pull requests, Workflows (lecture et écriture, nécessaire pour les fichiers de workflow). Ces niveaux sont ceux de la section 1. S2 ne dit pas que cette liste est un minimum strict : non trouvé.

Qui crée le jeton : le propriétaire du dépôt, à la main, ou une app GitHub créée par lui (S2 : le jeton d'installation de l'app expire au bout d'une heure et doit être renouvelé). Le jeton reste dans les secrets du dépôt, jamais dans `renovate.json`.

Coût en minutes de CI sur dépôt public : S8, 2026-12-03, indique que les runners GitHub-hosted standard sont gratuits sur les dépôts publics (« The use of standard GitHub-hosted runners is free: In public repositories »), et que les runners self-hosted sont aussi listés comme gratuits (« remains free independently and does not reduce the included compute usage »). Le coût exact en minutes pour un dépôt public : non trouvé dans les docs Renovate (S5 ne parle pas de coût). Une fréquence de cron (S5 : exemple « every 15 minutes ») ne se traduit pas en minutes dans les sources lues.

## 5. Délai de 7 jours (`minimumReleaseAge`) et Dependency Dashboard

`minimumReleaseAge` (S9, 2026-12-03) :

- Renovate attend la durée fixée pour « each separate version » avant de proposer la mise à jour, et ajoute un status check « pending » pendant l'attente.
- Le délai ne s'applique bien aux gestionnaires qui l'intègrent : Cargo, npm, pnpm, Yarn (gestionnaire npm), Poetry (S9). Les autres gestionnaires « do not integrate with the minimum release age of their package manager ».
- Renovate exige que le registre fournisse un horodatage de publication (« To prevent supply-chain attacks, Renovate requires that the registry/datasource provides the timestamp »).
- Valeur par défaut de `minimumReleaseAge` : non trouvé dans S9. S9 donne la valeur par défaut de `minimumReleaseAgeBehaviour` (`timestamp-required`), pas celle du délai lui-même.
- Même comportement dans les deux options : S9 ne fait aucune distinction entre hébergé et auto-hébergé, donc rien n'indique une différence. Mais S9 ne dit pas non plus qu'elle est identique : non trouvé. Une vérification concrète (PR de test sur un paquet npm récent) reste à faire avant de s'y fier.

Dependency Dashboard (S10, 2026-12-03) :

- Existe : Renovate crée une issue qui sert de tableau de bord (« shows an overview of the state of your repositories' dependencies »). Elle se active avec le preset `:dependencyDashboard` ou `dependencyDashboard.enabled: true`.
- Dans l'app hébergée : oui, la permission Issues sert à le créer (S1 : « Create Dependency Dashboard or Config Warning issues »).
- Dans l'auto-hébergé : oui, Issues lecture et écriture figure dans S2 et S4.
- S10 ne dit pas que le tableau de bord dépend du mode d'hébergement : pas de différence trouvée, mais non trouvé pour une confirmation explicite.
- Dans S10 : les vulnérabilités restent traitées immédiatement, même avec l'approbation activée.

## Tableau comparatif

| Critère | App GitHub Mend hébergée | Action `renovatebot/github-action` (auto-hébergée) |
| --- | --- | --- |
| Installation | Application GitHub, installée par l'owner ou un admin de dépôt (S7, S3) | Workflow dans le dépôt, secret à créer (S5) |
| Permissions d'écriture sur le code | Code (contenu) en lecture et écriture (S1) | Contents en lecture et écriture si jeton à grain fin ou app (S2) ; PAT `repo` (S5) |
| Permission Workflows | Lecture et écriture (S1) : oui, peut modifier `.github/workflows/` | Lecture et écriture pour app ou grain fin (S2) ; scope `workflow` pour PAT classique (S5) |
| Périmètre à l'installation | Tout le compte ou dépôts choisis (S7). Pour l'app Mend, le choix proposé n'est pas documenté : non trouvé | Le jeton choisit ses dépôts (grain fin) ou tout l'accès du compte (PAT classique, S5) |
| Données conservées | Dépendances et versions par dépôt, infos sur les PR créées ; code source non conservé après le job (S1) | Aucune donnée chez Mend, hors badge Merge Confidence (vu en extrait, non ouvert) |
| Durée de conservation chez Mend | Journaux d'audit 90 jours, sauvegardes 30 jours (S11) ; durée spécifique à Renovate : non trouvé | Sans objet côté Mend |
| Lecture du code par un tiers | Clonage temporaire chez Mend (S1) | Le runner GitHub clone le dépôt (contrôle chez le propriétaire) |
| Coût CI public | Non applicable (service hébergé) | Runners GitHub-hosted gratuits sur dépôt public (S8) ; minutes exactes pour Renovate : non trouvé |
| Coût financier | Gratuit (S3) | Gratuit (S8 pour les runners publics) |
| minimumReleaseAge | Même doc (S9), différence non trouvée | Même doc (S9), différence non trouvée |
| Dependency Dashboard | Oui, permission Issues (S1) | Oui, permission Issues (S2, S4) |
| Risque principal (sécurité) | Un tiers détient une app avec écriture sur le code et les workflows | Le jeton (surtout PAT classique) ; le workflow lance du code du dépôt à chaque exécution |

## Points à trancher par le responsable sécurité

1. Pour l'app hébergée, la permission Workflows en lecture et écriture est celle qui permet de modifier `.github/workflows/` (S1, S6). Les sources lues ne disent pas si un réglage de `renovate.json` peut retirer cette capacité sans retirer la permission : non trouvé.
2. Pour l'auto-hébergé, éviter le PAT classique (S5 : scope `repo` large). Préférer une app GitHub créée par le propriétaire, installée sur le seul dépôt, ou un PAT à grain fin, en sachant que S5 signale des manques de permissions (Checks).
3. Confirmer que le délai de 7 jours s'applique au gestionnaire de paquets du dépôt : S9 ne couvre que npm, pnpm, Yarn, Cargo et Poetry.
4. Lire la politique de confidentialité Mend (non ouverte ici) avant d'installer l'app hébergée.
