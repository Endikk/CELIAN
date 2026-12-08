# Installation de Renovate : verdict [SECU]

| Champ | Valeur |
| --- | --- |
| Date | 2026-12-03 |
| Auteur | [SECU] |
| Tâche | T026 de [`specs/003-validation-pipeline/tasks.md`](../../specs/003-validation-pipeline/tasks.md) |
| Trace | FR-014, RS-09, [ADR-016](../adr/ADR-016-images-sans-date.md), R-07, R-38 |
| Décision | Lucas choisit l'option et installe (T027) |

Toutes les sources ont été lues le 2026-12-03. Les pages de docs.renovatebot.com
disent correspondre à « Mend Renovate 45.14.1 ». La recherche web
[R4](../../specs/003-validation-pipeline/research/r4-renovate-droits.md) a été
relue fait par fait : ce document ne reprend que ce qui a été revérifié à la
source, et la section « Écarts avec R4 » dit ce qui change. « Non trouvé » veut
dire que la source lue ne le dit pas.

## Verdict

Acceptable, sous conditions. Option recommandée : l'app GitHub hébergée
« Renovate » de Mend, installée sur le seul dépôt `Endikk/CELIAN`. Deux
conditions se remplissent avant l'installation (P1 et P2), les autres ensuite.

Pourquoi elle plutôt que Renovate auto-hébergé. La menace principale de CELIAN
est un agent détourné qui a le shell et un jeton avec Contents et Workflows en
écriture (R-07). L'auto-hébergé met dans le dépôt la clé privée d'une app qui a
Issues en écriture, donc le moyen de cocher le tableau de bord à la place de
Lucas (ADR-016). Un agent peut fusionner sur `main` un workflow qui lit cette
clé. L'app hébergée garde sa clé chez Mend, hors de portée des agents, et
n'ajoute aucun secret au dépôt. Son prix : un tiers détient l'écriture sur le
dépôt. Le code est public, donc Mend n'apprend rien de secret en le lisant ; le
risque d'écriture se réduit par la condition P2 (constat C1).

Le principe VI tient pour les dépendances directes de chaque gestionnaire
utilisé, sous la dérogation de l'ADR-016 pour trois registres. Il ne tient pas
pour les versions transitives que régénèrent les fichiers de verrouillage
(C2). Le front npm du blueprint n'est suivi par aucun gestionnaire (C5).

## Ce que Lucas fait

### Avant l'installation

- P1. Condition 3 de l'ADR-016, encore ouverte dans `ROADMAP.md` (« Actions de
  Lucas, hors GATE ») : révoquer l'ancien jeton classique, puis essayer le jeton
  des agents sur un ticket de test, par un `PATCH` REST et par la mutation
  GraphQL `updateIssue`. Les deux doivent rendre 403.
- P2. Chaque contrôle requis de `.github/rulesets/main.json` porte
  `"integration_id": 15368`, l'identifiant de l'app GitHub Actions (G7). [OPS]
  écrit le changement dans une PR, Lucas l'applique par
  `scripts/github/apply-settings.sh`. Raison au constat C1.

### À l'écran d'installation

1. Ouvrir <https://github.com/apps/renovate>. La page doit montrer l'app
   « Renovate », développeur « mend », « free to install for both public and
   private repositories » (M3). Un autre nom ou un autre éditeur : arrêter.
2. Installer sur le compte `Endikk`.
3. Repository access : choisir « Only select repositories », puis
   `Endikk/CELIAN` et lui seul (G1). Refuser « All repositories ».
4. Comparer les permissions que GitHub affiche au tableau ci-dessous. GitHub
   les montre pendant l'installation (G1). Une permission absente du tableau, ou
   d'un niveau plus haut, fait annuler l'installation et revenir vers [SECU].

   | Permission | Niveau attendu (RV1) |
   | --- | --- |
   | Dependabot alerts | lecture |
   | Administration | lecture |
   | Metadata | lecture |
   | Checks | lecture et écriture |
   | Contents (la doc de Renovate écrit « Code ») | lecture et écriture |
   | Commit statuses | lecture et écriture |
   | Issues | lecture et écriture |
   | Pull requests | lecture et écriture |
   | Workflows | lecture et écriture |
   | Email, permission de compte | lecture, seulement en cas de connexion au portail de Mend |

5. Si GitHub renvoie vers le portail de Mend (developer.mend.io) et demande une
   connexion : elle donne à Mend l'adresse e-mail du compte (RV1). Que
   l'installation l'exige : non trouvé. Ne se connecter que si le portail
   bloque. Après usage, retirer l'autorisation dans Settings, Applications,
   Authorized GitHub Apps : cela désactive les jetons émis au nom de Lucas
   (G3).
6. Si Renovate ouvre une PR d'accueil malgré le `renovate.json` existant, ne
   pas la fusionner : la transmettre à [SECU].

### Après l'installation

- A1. Une demande de permissions de plus venue de Mend ne s'accepte pas avant
  une relecture [SECU]. Tant que le propriétaire n'accepte pas, l'app garde ses
  permissions actuelles (G2).
- A2. Renovate n'entre jamais dans `bypass_actors`. Aucun `automerge`.
- A3. Une PR de sécurité, qui passe sans délai (`vulnerabilityAlerts`,
  `osvVulnerabilityAlerts`), ne se fusionne que si la matrice entière est verte
  sur la PR. Depuis le 2026-12-04 (T036), `blueprint-matrix` est requis dans le
  ruleset ; avant, celui qui fusionnait le vérifiait et l'écrivait dans la PR (C4).
- A4. Une PR de Renovate qui touche `apps/cli/requirements.lock` ou un
  `packages.lock.json` du blueprint : celui qui fusionne relève la date de
  publication de chaque version nouvelle du fichier que Renovate n'a pas
  proposée lui-même (pypi.org, nuget.org), et l'écrit dans la PR. Moins de
  7 jours sans avis de sécurité : refus. La règle tient jusqu'à ce que [DEV]
  l'automatise (C2).
- A5. Tableau de bord : Lucas seul le coche, une fois par semaine (ADR-016).
- A6. Incident publié chez Mend : Lucas désinstalle l'app. Une app désinstallée
  perd l'accès aux ressources du compte (G3). [SECU] relit ensuite ce qui est
  entré sur `main` depuis le dernier état sûr.

## Faits vérifiés

### Permissions de l'app hébergée

RV1 donne le tableau « Global Permissions » de l'app de Mend, repris dans
l'écran d'installation ci-dessus, avec ses raisons : Administration en lecture
pour « Read branch protections and to be able to assign teams to PRs »,
Workflows en écriture pour « Explicit permission needed to update workflows »,
Issues pour « Create Dependency Dashboard or Config Warning issues ». M3 ne
liste aucune permission. Qu'on puisse réduire une permission de l'app à
l'installation : non trouvé (G1 dit seulement que GitHub les affiche).

### Permissions recommandées pour une app créée par le propriétaire

| Permission | RV2 (doc Renovate) | M4 (doc Mend, auto-hébergé) |
| --- | --- | --- |
| Administration | lecture | lecture |
| Checks | lecture et écriture | lecture et écriture |
| Commit statuses | lecture et écriture | lecture et écriture |
| Contents | lecture et écriture | lecture et écriture |
| Dependabot alerts | lecture | lecture, « optional » |
| Issues | lecture et écriture | lecture et écriture |
| Merge queues | lecture et écriture, « needed to enqueue pull requests when the repository uses a merge queue » | absent |
| Metadata | lecture | lecture |
| Pull requests | lecture et écriture | lecture et écriture |
| Workflows | lecture et écriture | lecture et écriture |
| Members (organisation) | lecture | lecture |

RV2 : « The installation tokens expire after 1 hour and need to be regenerated
regularly », et cite `actions/create-github-app-token` pour les renouveler. G5 :
ce jeton se limite à des dépôts (`repositories`) et à des permissions choisies,
et il est révoqué à la fin du job sauf `skip-token-revoke`. RV2, pour un PAT
classique : « The PAT must have the `repo` scope », plus `workflow` pour les
fichiers de workflow. G6 : une app qui doit modifier `.github/workflows` demande
la permission « Workflows ».

### Données vues et gardées par Mend

- Code : « the app needs to temporarily clone source code », et « does not
  keep the source code anywhere after jobs are completed » (RV1).
- Base de données : « a list of dependencies and versions per repo », plus des
  informations de base sur les PR créées (RV1). Durée de conservation : non
  trouvé.
- Merge Confidence : Mend « anonymizes and aggregates package use and update
  success rates » dans l'app hébergée (RV1).
- Journaux : « logs for the most recent 2 weeks of logs, for each repository »,
  visibles par toute personne qui a l'écriture sur le dépôt et se connecte avec
  son compte GitHub (RV4).
- Rythme de l'offre gratuite « Community Cloud » : un job toutes les 4 heures,
  un job à la fois par organisation, 30 minutes au plus (RV3). L'offre qui
  s'applique à un dépôt public personnel : non trouvé.
- Politique de confidentialité (M1), « Last Updated: August 2025 » : responsable
  White Source Ltd., Givatayim, Israël ; pour les utilisateurs, nom, nom
  d'utilisateur, e-mail et activité sur les services ; des informations reçues
  des applications tierces comme GitHub, selon leurs réglages ; données clients
  hébergées « in the U.S. or in the EU », traitements possibles aux États-Unis,
  en Israël et au Royaume-Uni ; contact `privacy@mend.io`. Renovate et le code
  source : non trouvé.
- Conservation (M2, sans date) : journaux d'audit 90 jours, sauvegardes
  30 jours, données de compte tant que le compte est actif. Renovate, code et
  données de dépôt : non trouvé.
- Auto-hébergé : Renovate « does not "phone home", send telemetry, or need to
  request information from Mend » ; les badges Merge Confidence sont publics, et
  Renovate « does not identify the source user or repository when requesting
  them » (RV1).

### Le délai de 7 jours

- `minimumReleaseAge` ajoute le contrôle `renovate/stability-days` ;
  `internalChecksFilter` vaut `strict` par défaut et filtre les versions en
  attente (RV6). Valeur par défaut de `minimumReleaseAge` : non trouvé.
  `renovate.json` écrit `"7 days"`.
- Le délai vaut pour chaque source qui donne une date de publication. RV5 tient
  le tableau : Docker seulement sur Docker Hub (`tag_last_pushed`) ; GitHub
  Releases et GitHub Tags sur github.com ; PyPI ; NuGet v3 ; npm ; Terraform
  Provider sur registry.opentofu.org. Sans date : Git Refs, Git Tags, Custom,
  et les registres Docker autres que Docker Hub, dont ghcr.io et quay.io.
- Source sans date : depuis Renovate 42, « the absence of a release timestamp
  will be treated as if the release is not yet past the timestamp » (RV5).
  `minimumReleaseAgeBehaviour` vaut `timestamp-required` par défaut, et
  `timestamp-optional` « will treat a release without a releaseTimestamp as
  stable » (RV6). `renovate.json` écrit `timestamp-required` en tête : le
  comportement ne dépend pas de la version de Renovate, hébergée ou non.
- Condensats : un `pinDigest` est daté par « the newest version matching the
  current value ». Les registres sans date, « such as GHCR, Quay or ECR »,
  « cannot be aged », et ces mises à jour sont « held indefinitely » sous
  `timestamp-required` (RV5).
- Tableau de bord : « You can force the dependency update by requesting it via
  the Dependency Dashboard » (RV5).
- Sécurité : « Security updates bypass any `minimumReleaseAge` checks » (RV5).
  `osvVulnerabilityAlerts` ne couvre que les dépendances directes, pour les
  sources crate, go, hackage, hex, maven, npm, nuget, packagist, pypi et
  rubygems (RV6).
- Gestionnaires de paquets : le réglage de Renovate est indépendant de celui du
  gestionnaire, et l'écart « can lead to a transitive dependency being
  introduced, which Renovate is not aware of » ; « Renovate does not currently
  manage any transitive dependencies ». Le tableau d'intégration ne liste que
  Cargo, mise, npm, pnpm, Yarn, PDM, uv et Poetry, uv sans aucune intégration ;
  « Managers that are not listed do not integrate » (RV5).
- Différence entre hébergé et auto-hébergé : aucune dans RV5 et RV6, qui n'en
  parlent pas. Non trouvé dans un sens comme dans l'autre.

### Tenue du principe VI, gestionnaire par gestionnaire

Fichiers lus dans le dépôt le 2026-12-03 ; sources des gestionnaires dans RV7.

| Gestionnaire | Ce qu'il suit dans CELIAN | Source | Datée (RV5) | Verdict |
| --- | --- | --- | --- | --- |
| github-actions | actions figées par SHA dans `.github/workflows/` et les workflows du blueprint | github-tags, github-runners | oui (github-runners : dates fixées dans le code de Renovate) | tient |
| pre-commit | `.pre-commit-config.yaml`, dépôts sur github.com | github-tags | oui | tient. Source des `additional_dependencies` Python : non trouvé ; leurs pins suivent le lock à la main |
| regex | modèle pre-commit du blueprint | github-tags | oui | tient |
| pep621 | `cli/pyproject.toml` | pypi | oui | tient |
| pip-compile | `cli/requirements.lock` | pypi | oui | tient pour les paquets proposés. Ne tient pas pour une version transitive choisie par uv à la régénération (C2) |
| nuget | `.csproj` et `packages.lock.json` de l'API | nuget, nuget.org v3 (`nuget.config`) | oui | tient pour les paquets directs. Ne tient pas pour les transitives du verrou (C2) |
| dockerfile | Dockerfile de l'API et du front | docker | Docker Hub oui (node, nginx) ; mcr.microsoft.com non | tient, sous l'ADR-016 pour mcr.microsoft.com |
| regex | variables `_IMAGE`, images de la couche locale | docker | Docker Hub oui ; ghcr.io (Flux, zot) et quay.io (Keycloak) non | tient, sous l'ADR-016 |
| regex et préréglage `customManagers:githubActionsVersions` | versions sous `# renovate:` dans l'installeur, les contrôles préalables et les workflows | github-releases, pypi | oui | tient |
| terraform | fournisseurs de la couche `gcp` | terraform-provider, registry.opentofu.org | oui | tient |
| npm | `src/front/package.json.jinja` | npm | sans objet | non suivi : le motif par défaut `/(^\|/)package\.json$/` ne lit pas un nom en `.jinja` (C5) |

Le gestionnaire kustomize n'a pas été relu.

## Comparaison des deux options

| Critère | App hébergée de Mend | Auto-hébergé, app créée par Lucas |
| --- | --- | --- |
| Clé de l'app | chez Mend | chez Lucas, puis dans un secret de CELIAN |
| Permissions | fixées par Mend (RV1) | choisies : liste de RV2 sans Members (compte personnel) ni Merge queues (aucune file de fusion dans `main.json`) |
| Écriture sur `.github/workflows/` | oui | oui, sinon les actions des workflows de CELIAN ne montent plus (G6) |
| Jetons | émis par Mend, invisibles pour le dépôt | jeton d'une heure par exécution, révoqué en fin de job (RV2, G5). Expiration de la clé privée : non trouvé |
| Ce qu'un agent détourné y gagne | rien de plus que son propre jeton | la clé, s'il fait fusionner un workflow qui la lit : Issues et Commit statuses en écriture |
| Tiers qui voit le code | Mend, par un clone temporaire ; il garde la liste des dépendances, les PR et deux semaines de journaux | personne d'autre que GitHub. Les journaux d'Actions d'un dépôt public sont publics |
| Version de Renovate | choisie par Mend, sans nos 7 jours | figée par condensat ; l'image par défaut est `ghcr.io/renovatebot/renovate` (RV8), donc sous l'approbation de l'ADR-016 |
| Coût | gratuit (M3) | runners standard gratuits sur un dépôt public (G8) |
| Entretien | aucun | un workflow, un environnement, une clé à faire tourner |

Sur Workflows en écriture, analyse [SECU] : aucun workflow de CELIAN ne lit de
secret (aucun `secrets.` dans `.github/workflows/`) et le jeton par défaut est
en lecture seule (`apply-settings.sh`). Avec Contents seul, un attaquant fait
déjà tourner du code dans la CI en modifiant un script qu'un workflow appelle.
La permission ajoute donc peu aujourd'hui, dans les deux options. Elle pèsera
davantage le jour où un workflow de CELIAN recevra un secret ou une confiance
OIDC vers GCP : ce jour-là, ce verdict se relit.

## Constats, par gravité réelle

### C1. Élevée : les contrôles requis acceptent n'importe quelle source

Ce qui fuit : l'intégrité de `main`, donc de chaque projet généré ensuite.
Effort : détenir l'identité de Renovate, par un incident chez Mend ou par la clé
volée en auto-hébergé. Touchés : toute personne qui génère un projet après la
fusion. Dans les deux options, Renovate a Commit statuses et Checks en
écriture. Le ruleset ne fixe aucun `integration_id`, et G4 : « Any person or
integration with write permissions to a repository can set the state of any
status check in the repository ». Une identité Renovate compromise peut donc
poser un statut vert sur les onze contrôles requis d'une PR que la CI n'a pas
validée. Avec une source fixée, « If the status is set by any other person or
integration, merging won't be allowed » (G4). Correction : P2. Le jeton des
agents n'a que la lecture sur Commit statuses (`docs/securite/jeton-github.md`),
il n'est pas concerné.

Reste ouvert : le ruleset demande zéro approbation. Qu'une app avec Contents et
Pull requests en écriture puisse fusionner une PR verte : non trouvé sur la page
de l'API de fusion (G9). Si c'est le cas, une identité compromise fusionne une
PR piégée dont la CI passe vraiment (question Q1).

### C2. Moyenne : les transitives des verrous échappent au délai

Fichiers : `cli/requirements.lock`, produit par `uv pip compile` (uv listé sans
intégration), et les `packages.lock.json` de l'API (NuGet absent du tableau).
Le gestionnaire pip-compile marque `indirect` les transitives, désactivées par
défaut sauf alerte, et monte un paquet par `--upgrade-package` (RV7). Mais la
version transitive qu'uv ou NuGet choisit pendant la régénération ne passe pas
par le délai (RV5). Effort : publier une version piégée d'une dépendance
transitive dans les 7 jours qui précèdent une montée directe. Touchés : les
utilisateurs de la CLI et les projets générés, par l'API .NET. Correction : A4
en attendant ; puis [DEV] fait porter l'âge par le gestionnaire de paquets.
Piste pour uv : R-09 relève `--exclude-newer "7 days"` pour `uv tool run`
([SECU], 2026-11-19). Qu'`uv pip compile` l'accepte et que le gestionnaire
pip-compile de Renovate rejoue l'option : non vérifié. Pour NuGet : non trouvé.

### C3. Moyenne : le tableau de bord force toute mise à jour

Toute personne ou app qui écrit dans le ticket du tableau de bord peut forcer
une mise à jour avant ses 7 jours, pour n'importe quelle dépendance (RV5). « Lucas
seul » ne tient que par P1. L'option hébergée ne met aucune écriture sur les
tickets à portée des agents ; l'auto-hébergée en met une si la clé fuit.

### C4. Moyenne : l'exception de sécurité sans la matrice requise

Le principe VI laisse passer un correctif sans délai si sa PR passe toute la
matrice. `renovate.json` pose `vulnerabilityAlerts.minimumReleaseAge: null` et
`osvVulnerabilityAlerts: true`. Le ruleset n'exige pas encore `blueprint-matrix`
(T035, T036). Correction : A3.

### C5. Basse pour le principe VI, à arbitrer : le front npm n'est pas suivi

Aucune mise à jour automatique, donc aucune entorse au délai. Mais aucun
correctif non plus : un projet généré part avec les versions figées du front,
jusqu'à ce que son propre Renovate les monte (research, RS-06). Question Q2.

### C6. Basse : les données confiées à Mend

Le dépôt est public. Mend garde la liste des dépendances, des informations sur
les PR (durée non trouvée), deux semaines de journaux, et l'e-mail de qui se
connecte au portail. Acceptable pour CELIAN.

## Option de repli : Renovate auto-hébergé

Si Lucas refuse qu'un tiers écrive dans le dépôt. Conditions, en plus de P1, P2
et A1 à A6 :

- B1. App créée par Lucas, installable « Only on this account » (G10), installée
  sur `Endikk/CELIAN` seul. Webhook désactivé : Renovate tourne sur un cron, et
  G10 dit de décocher « Active » quand l'app « does not need to respond to
  webhooks ».
- B2. Permissions : la liste de RV2, sans Members ni Merge queues.
- B3. Clé privée dans un secret d'environnement `renovate`, branches de
  déploiement limitées à `main`. Les secrets d'environnement ne vont qu'aux
  jobs qui utilisent l'environnement (G11). Le fichier `.pem` téléchargé se
  supprime une fois le secret posé. Rotation tous les 90 jours, comme le jeton
  des agents.
- B4. `actions/create-github-app-token` figé par SHA, avec `repositories:
  CELIAN` et des entrées `permission-*` explicites, sans `skip-token-revoke`
  (G5).
- B5. `renovatebot/github-action` figé par SHA, image figée par condensat.
- B6. Jamais de PAT classique, jamais de `GITHUB_TOKEN` en écriture pour
  Renovate.

Risque qui reste et qui écarte cette option en premier choix : un agent peut
faire fusionner sur `main` un workflow qui lit la clé. Un réviseur obligatoire
sur l'environnement (G11) le bloquerait, au prix d'une approbation de Lucas à
chaque exécution.

## Questions ouvertes

- Q1, pour [OPS] puis Lucas. Une app avec Contents et Pull requests en écriture
  peut-elle fusionner une PR verte quand le ruleset ne demande aucune
  approbation ? Si oui, faut-il une règle qui réserve la fusion sur `main` ?
- Q2, pour le DSI. Le Renovate de CELIAN doit-il suivre
  `src/front/package.json.jinja` ? Le fichier porte une balise Jinja à la
  ligne 2 (`{{ project_name }}`) : que le gestionnaire npm le lise malgré elle
  n'est pas vérifié.
- Q3, vue à l'installation. L'offre de Mend qui s'applique à CELIAN, et si le
  portail exige une connexion : non trouvé.

## Écarts avec R4

- R4, section 5, lit le tableau d'intégration de RV5 comme la liste des
  gestionnaires où le délai s'applique. C'est la liste des gestionnaires de
  paquets qui reçoivent aussi l'âge pendant la régénération des verrous. Le
  délai de Renovate vaut pour toute source qui donne une date.
- R4 n'avait pas ouvert la politique de confidentialité. Lue : datée d'août
  2025, elle ne nomme ni Renovate ni le code source.
- Journaux de l'app hébergée : R4 n'avait pas de durée. RV4 donne deux
  semaines.
- `GITHUB_TOKEN` : R4 relevait deux lectures contradictoires du README de
  l'action. Lu : « can be also used; however, workflows run on RenovateBot's
  PRs will need to be manually approved » (RV8). Non retenu dans les deux cas.
- R4 ne croisait pas Checks et Commit statuses en écriture avec le ruleset :
  constat C1, nouveau.

## Sources

| Réf | Source | Lue le | Ce qu'elle établit ici |
| --- | --- | --- | --- |
| RV1 | <https://docs.renovatebot.com/security-and-permissions/> | 2026-12-03 | Permissions de l'app hébergée et raisons ; clone temporaire, code non gardé, base des dépendances, Merge Confidence ; auto-hébergé sans télémétrie ; Mend Renovate 45.14.1 |
| RV2 | <https://docs.renovatebot.com/modules/platform/github/> | 2026-12-03 | Permissions d'une app et d'un PAT à grain fin ; PAT classique `repo` et `workflow` ; jeton d'installation d'une heure ; Merge queues |
| RV3 | <https://docs.renovatebot.com/mend-hosted/overview/> | 2026-12-03 | Offre « Community Cloud » : toutes les 4 heures, un job par organisation, 30 minutes |
| RV4 | <https://docs.renovatebot.com/troubleshooting/> | 2026-12-03 | Journaux de l'app hébergée : deux semaines par dépôt, lus par qui a l'écriture |
| RV5 | <https://docs.renovatebot.com/key-concepts/minimum-release-age/> | 2026-12-03 | Sources datées ou non ; comportement sans date ; condensats ; forçage par le tableau de bord ; mises à jour de sécurité ; tableau d'intégration et transitives |
| RV6 | <https://docs.renovatebot.com/configuration-options/> | 2026-12-03 | `minimumReleaseAge`, `minimumReleaseAgeBehaviour`, `minimumReleaseAgePackageManagerSync`, `internalChecksFilter`, `osvVulnerabilityAlerts`, `lockFileMaintenance` désactivé par défaut |
| RV7 | <https://docs.renovatebot.com/modules/manager/github-actions/>, <https://docs.renovatebot.com/modules/manager/pre-commit/>, <https://docs.renovatebot.com/modules/manager/pip-compile/>, <https://docs.renovatebot.com/modules/manager/nuget/>, <https://docs.renovatebot.com/modules/manager/npm/> | 2026-12-03 | Sources de chaque gestionnaire ; pre-commit désactivé par défaut ; transitives `indirect` de pip-compile ; motifs par défaut de nuget et npm |
| RV8 | <https://github.com/renovatebot/github-action> | 2026-12-03 | Types de jeton ; app GitHub et `actions/create-github-app-token` ; image par défaut `ghcr.io/renovatebot/renovate` |
| M1 | <https://www.mend.io/privacy-policy/> | 2026-12-03 | Politique de confidentialité, « Last Updated: August 2025 » |
| M2 | <https://www.mend.io/data-retention-and-archiving-policy/> | 2026-12-03 | Durées de conservation ; page sans date |
| M3 | <https://github.com/apps/renovate> | 2026-12-03 | Nom, éditeur « mend », gratuité ; aucune liste de permissions |
| M4 | <https://docs.mend.io/renovate/latest/set-up-mend-renovate-self-hosted-app-for-github> | 2026-12-03 | Permissions d'une app auto-hébergée selon Mend ; Dependabot alerts optionnel ; page sans date |
| G1 | <https://docs.github.com/en/apps/using-github-apps/installing-a-github-app-from-a-third-party> | 2026-12-03 | « All repositories » ou « Only select repositories » ; permissions affichées à l'installation |
| G2 | <https://docs.github.com/en/apps/using-github-apps/approving-updated-permissions-for-a-github-app> | 2026-12-03 | Sans acceptation, l'app « will still retain its current permissions » |
| G3 | <https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps> | 2026-12-03 | Désinstallation, suspension ; retrait de l'autorisation qui désactive les jetons émis au nom de l'utilisateur |
| G4 | <https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets> | 2026-12-03 | Source d'un contrôle requis ; statut posé par toute personne ou intégration qui a l'écriture |
| G5 | <https://github.com/actions/create-github-app-token> | 2026-12-03 | `repositories`, permissions choisies, jeton d'une heure, révocation en fin de job |
| G6 | <https://docs.github.com/en/apps/creating-github-apps/setting-up-a-github-app/choosing-permissions-for-a-github-app> | 2026-12-03 | Permission « Workflows » pour `.github/workflows` ; permissions minimales |
| G7 | <https://api.github.com/apps/github-actions> et <https://docs.github.com/en/rest/repos/rules> | 2026-12-03 | Identifiant 15368 de l'app GitHub Actions ; `integration_id` d'un contrôle requis |
| G8 | <https://docs.github.com/en/billing/concepts/product-billing/github-actions> | 2026-12-03 | Runners standard gratuits sur un dépôt public |
| G9 | <https://docs.github.com/en/rest/pulls/pulls> | 2026-12-03 | Permission exigée pour fusionner une PR : non trouvée sur la page |
| G10 | <https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app> | 2026-12-03 | « Only on this account » ; webhook « Active » à décocher |
| G11 | <https://docs.github.com/en/actions/deployment/targeting-different-environments/managing-environments-for-deployment> | 2026-12-03 | Secrets d'environnement réservés aux jobs de l'environnement ; branches de déploiement ; réviseurs |
| Dépôt | `renovate.json`, `.github/rulesets/main.json`, `.github/workflows/`, `scripts/github/apply-settings.sh`, `scripts/renovate/check-renovate.sh`, `cli/requirements.lock`, `blueprints/saas-b2b/src/nuget.config`, Dockerfile, `versions.tf` et `.pre-commit-config.yaml` du blueprint, `ROADMAP.md`, `docs/risques.md` (R-07, R-09), ADR-016, ADR-017, `docs/securite/jeton-github.md` | 2026-12-03 | État du dépôt sur la branche `docs/p4-s26-renovate-verdict`, issue de `5fbda76` |

## Installation faite le 2026-12-04

Par Lucas, après P1 (jetons classiques révoqués, essai du 403 réussi, ADR-016, note du 2026-12-04) et P2 (`integration_id` 15368 sur les treize contrôles requis, ruleset appliqué le 2026-12-04 à 00:54).

| Point | Constaté |
| --- | --- |
| App | « Renovate », développeur `mend`, depuis <https://github.com/apps/renovate> |
| Dépôts | Only select repositories : `Endikk/CELIAN` seul |
| Permissions en lecture | Dependabot alerts, Administration, Metadata, **Packages** |
| Permissions en lecture et écriture | Checks, Code, Commit statuses, Issues, Pull requests, Workflows |
| Permission utilisateur | Email addresses en lecture, à la connexion au portail de Mend |
| Produit choisi dans le portail | « Renovate Only » (pas « Mend Application Security », sous licence) |
| Mode | « Scan and Alert » : PR, tickets et checks ; « Scan Only » rendait Renovate silencieux |
| Offre et version | Community (gratuite), Renovate 45.12.0 |

Écart avec la liste attendue : l'écran demandait **Packages en lecture**, absent de la page <https://docs.renovatebot.com/security-and-permissions/> relue le 2026-12-04. Accepté par le DSI, confirmé par [SECU] (E28-10) : lecture seule, dépôt public, et CELIAN ne publie aucun paquet. Sa portée et sa raison ne sont décrites ni par cette page ni par <https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps>, lues le 2026-12-04. Le compte `Endikk` porte quatre paquets privés (`evan-api`, `evan-web`, `evan-gateway`, `evan-simulator`), liés au dépôt `Endikk/EVAN` ; Lucas a vérifié le 2026-12-05 qu'ils héritent leurs accès de ce dépôt, et la documentation de GitHub dit qu'un paquet lié hérite par défaut des permissions de son dépôt (<https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages>, lue le 2026-12-05). L'app, installée sur le seul `Endikk/CELIAN`, n'a donc aucun chemin vers eux ; l'acceptation tient. À relire par [SECU] à sa lecture mensuelle.

Premier passage le 2026-12-04 : tableau de bord #137, PR #135 (condensat de `postgres:18.7-trixie`, publié le 2026-11-26) et #136 (`markdownlint-cli2` v0.24.2, commit du 2026-11-20), toutes deux au-delà des 7 jours, vérifié à la source par le DSI ; golden régénéré dans chaque PR (D15). Alertes du tableau de bord : l'avertissement attendu sur `timestamp-optional`, un échec de recherche sur le faux fournisseur `evil/google` des données de test d'une politique (exclu par T041), et une erreur `pip-compile` disparue au passage suivant.
