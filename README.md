<!-- markdownlint-disable MD033 -->
<h1 align="center">CELIAN</h1>

<p align="center">
  Un entretien guidé, puis un dépôt d'architecture complet qui démarre en une commande.<br>
  Infrastructure en code, Kubernetes, CI/CD, sécurité et conventions Git, testés avant d'être livrés.
</p>

<p align="center">
  <a href="https://github.com/Endikk/CELIAN/actions/workflows/ci.yml"><img src="https://github.com/Endikk/CELIAN/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/Endikk/CELIAN/actions/workflows/golden-saas-b2b.yml"><img src="https://github.com/Endikk/CELIAN/actions/workflows/golden-saas-b2b.yml/badge.svg?branch=main" alt="Golden repo SaaS B2B"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-Apache--2.0-1f4e79" alt="Licence Apache-2.0"></a>
</p>

<p align="center">
  <img src="docs/media/golden-notes.jpg" width="640" alt="Écran Notes de l'application d'exemple du golden repo SaaS B2B : un formulaire d'ajout de note, la dernière note lue avec la mention « Served from the cache », et la liste des dernières notes.">
</p>

<p align="center"><sub>
  L'application d'exemple du golden repo SaaS B2B, démarrée par <code>task up</code> le 2026-12-01 :<br>
  une note écrite en base, puis relue par le cache.
</sub></p>

## Ce que fait CELIAN

On répond à une dizaine de questions : la cible, le type de projet, les contraintes. L'entretien produit une spec YAML
abstraite, qui dit `database: postgres` et jamais le nom d'un service. Le catalogue la traduit selon la cible, brique par
brique : sur un cloud, chaque brique est managée ou auto-hébergée, avec une raison écrite.

Le dépôt sort ensuite de blueprints Copier déjà testés, de façon déterministe. Un agent n'écrit que ce qui est propre au
projet, les ADR et les textes ; dans la version web, des règles écrites à partir de la spec et du catalogue tiennent ce
rôle. Avant la livraison, une validation automatique tourne et renvoie l'agent corriger en cas
d'échec. Plus tard, `copier update` apporte au projet les correctifs du blueprint.

```mermaid
flowchart LR
  E[Entretien guidé] --> S[Spec YAML abstraite]
  S --> C[Catalogue daté<br>service par cible]
  C --> B[Blueprint Copier testé]
  B --> D[Dépôt généré]
  D --> A[Agent : ADR et textes du projet]
  A --> V{Validation}
  V -- échec --> A
  V -- vert --> L[Livraison]
```

Le critère du MVP : une personne qui découvre CELIAN, mais qui connaît son propre projet, lance la commande, répond aux
questions, et obtient en moins de 15 minutes l'architecture de son projet sous forme de code : un dépôt qui démarre en
local, prêt à se déployer sur son GCP, avec une CI verte et le schéma C4 de son architecture.

## Où en est le projet

Le générateur tourne. Le plugin Claude Code, publié en version 0.1.4, mène l'entretien, fait écrire et valider la spec,
génère le dépôt, écrit ses ADR, lance les vérifications et fait le premier commit. Depuis la 0.1.4, les réponses de
l'entretien ne demandent plus d'autorisation en mode `default`. Le premier essai complet, cible GCP, a pris 7 min 17 s
de la première question au premier commit (T022, 2026-12-07).

Quatre changements sont arrivés sur `main` après le commit que lance le plugin 0.1.4 (`84bdf8ac`, son
[`celian.pin`](apps/plugin/celian.pin)). La cible locale s'appelle « Local » dans tout ce que voit l'utilisateur, jamais
« PC » ni « on-premise », puisque les serveurs sur site restent hors du MVP. Une question de charge attendue (`small`,
`medium`, `large`) dimensionne la couche GCP. La description du projet se demande après les choix qui fixent
l'architecture. Enfin, la page locale propose des réponses aux questions libres. L'entrée par `celian web`, depuis un
clone de `main`, a déjà tout cela ; le plugin publié l'aura à sa prochaine version. Le pin 0.1.5 attend qu'une exception
courte du scan de l'image de l'API soit levée (CVE-2026-136270, étape 57 de la
[spec 004](specs/004-claude-code-plugin/tasks.md)), parce que `copier update` ne la retirerait pas d'un projet déjà
généré.

Il reste à finir le second passage de l'essai T022, puis l'essai d'une personne qui ne connaît pas le projet.

| Phase | Objet | État |
| :--- | :--- | :--- |
| 0 | Cadrage : vision, PRD, constitution | terminée le 2026-11-15 |
| 1 | Benchmarks, ADR, catalogue daté | terminée le 2026-11-20 |
| 2 | Golden repo SaaS B2B, construit à la main | terminée le 2026-12-01 |
| 3 | Template Copier, JSON Schema de la spec, schéma C4 | terminée le 2026-12-03 |
| 4 | Validation croisée de chaque blueprint sur chaque cible | terminée le 2026-12-05 |
| 5 | Plugin Claude Code et page web locale : entretien, génération, validation | en cours |
| 6 | Essai avec une personne extérieure | à venir |

Le détail, phase par phase et décision par décision, est dans la [feuille de route](ROADMAP.md).

## Utiliser CELIAN

Deux portes mènent au même parcours : les mêmes questions, la même CLI, le même dépôt à la fin. Le
[guide utilisateur](docs/guide-utilisateur.md) le suit pas à pas, de l'installation au premier `task up` et à la cible
GCP, avec ce que change chaque réponse et quoi faire en cas d'échec.

Dans Claude Code, par le plugin :

```text
/plugin marketplace add Endikk/CELIAN
/plugin install celian@celian
/celian:start
```

Sans Claude Code, par la page web locale. La CLI la sert sur `127.0.0.1` et n'appelle aucune API d'IA. Pour une question
libre, la page propose la valeur par défaut puis des valeurs tirées des réponses précédentes, et « Autre, je l'écris »
ouvre le champ. Depuis un clone
complet de CELIAN, dans le dossier où garder les réponses de l'entretien :

```bash
git clone https://github.com/Endikk/CELIAN.git
pipx install --editable ./CELIAN/apps/cli
celian web --github-account <votre-compte>
```

Le compte GitHub est facultatif : il sert à proposer le dépôt et les relecteurs.

Le [README du plugin](apps/plugin/README.md) et celui de la [page web](apps/web/README.md) disent le reste.

## Prérequis

Le parcours complet passe par ces outils : générer le dépôt, passer ses hooks et ses contrôles, le démarrer en local,
faire le premier commit, pousser. `celian doctor` les cherche sur le `PATH` avant la première question de l'entretien.
Il nomme chaque outil absent avec son lien d'installation officiel, puis s'arrête avec le code 2. Pour les outils que
le script `tests/tools/install.sh` du projet installe, il donne à la place une seule commande, ce script, qui fige leur
version et vérifie leur SHA-256. Il n'en lance aucun et
ne lit donc pas leur version : c'est le projet rendu qui la vérifie, par `task up` au démarrage et par les contrôles de
`task check`.

| Outil | Sert à | Installation |
| :--- | :--- | :--- |
| `git` | `generate`, `commit`, `push` | <https://git-scm.com/install/> |
| `pre-commit` | `hooks`, `commit` | <https://pre-commit.com/#install> |
| `betterleaks` | `hooks`, `check`, `commit` | <https://github.com/betterleaks/betterleaks/releases/tag/v1.10.1> |
| `task` | `check`, `test`, `up` | <https://taskfile.dev/docs/installation> |
| `conftest` | `check`, `test` | <https://www.conftest.dev/install/> |
| `kubeconform` | `check` | <https://github.com/yannh/kubeconform#installation> |
| `kustomize` | `check` | <https://kubectl.docs.kubernetes.io/installation/kustomize/> |
| `kubectl` | `check`, `up` | <https://kubernetes.io/docs/tasks/tools/> |
| `tofu` | `check` | <https://opentofu.org/docs/intro/install/> |
| `trivy` | `check` | <https://trivy.dev/docs/latest/getting-started/installation/> |
| `docker` | `test`, `up` | <https://docs.docker.com/engine/install/> |
| `kind` | `up` | <https://kind.sigs.k8s.io/docs/user/quick-start/#installation> |
| `openssl` | `up` | <https://openssl-library.org/source/> |
| `awk` | `check`, `up` | <https://www.gnu.org/software/gawk/> |
| `gh` | `push` | <https://github.com/cli/cli#installation> |

`generate` est la commande de la CLI, `hooks` désigne les hooks pre-commit du projet rendu, `check`, `test` et `up` ses
commandes `task`, et `push` la création du dépôt GitHub par `gh`, puis le premier envoi. Les liens ont été lus le
2026-12-05, celui de `gh` le 2026-12-07. Celui de Betterleaks pointe la version 1.10.1 que le projet épingle : le README
de Betterleaks installe la version 2, que le hook du projet refuse. Sous macOS, `openssl` et `awk` viennent avec le
système, et aucun moteur de conteneurs libre n'est encore validé (risque R-26).

La liste fait foi dans [`apps/plugin/data/prerequisites.yaml`](apps/plugin/data/prerequisites.yaml), et un test vérifie que ce
tableau la reprend ligne pour ligne. Depuis un clone de CELIAN, sept de ces outils s'installent aux versions du projet,
avec la somme SHA-256 de chaque archive vérifiée :

```bash
bash golden/saas-b2b/tests/tools/install.sh ~/.local/bin task conftest kubeconform kustomize tofu trivy betterleaks
```

La CLI demande en plus Python 3.12 au moins, voir son [README](apps/cli/README.md).

## Essayer le golden repo

Il faut un moteur de conteneurs (Docker Engine 28 ou plus sous Linux ; sous macOS, aucun moteur libre n'est encore
validé), kind 0.33.0, kubectl 1.35 à 1.37, Task 3.54.0 et Git. Task s'installe avec sa somme SHA-256 vérifiée :

```bash
git clone https://github.com/Endikk/CELIAN.git
cd CELIAN
bash golden/saas-b2b/tests/tools/install.sh ~/.local/bin task    # ~/.local/bin doit être sur le PATH
```

Puis une seule commande :

```bash
cd golden/saas-b2b
task up                       # profil choisi selon la mémoire que déclare le moteur
PROFILE=standard task up      # ajoute Flux, Keycloak et Mailpit
```

`task up` crée un cluster kind, un miroir de registres, la passerelle, la base, le cache, l'API et le front, puis attend
que tout réponde. Tout écoute sur 127.0.0.1 seulement.

| Adresse | Ce qu'on y voit |
| :--- | :--- |
| <http://localhost:18080/> | l'écran Notes : écrire une note, la relire par le cache |
| <http://localhost:18080/api/readyz> | `ready` quand la base et le cache répondent |
| <http://localhost:18080/mail/> | Mailpit, qui capte les mails du cluster (profil standard) |
| <http://localhost:18080/admin/> | la console Keycloak (profil standard) |

Durées relevées le 2026-12-01 sur un Mac arm64 en Wi-Fi, avec OrbStack et le cache de construction du moteur déjà
rempli. Elles dépendent du poste et du réseau, et ne sont pas une promesse.

| Profil | Premier démarrage | Redémarrage | Volume tiré |
| :--- | :--- | :--- | :--- |
| lite | 225 et 262 s | 54 et 63 s | 301 MB |
| standard | 326, 813 et 940 s | 88 s | 820 MB |

`task down` retire le cluster et garde le miroir, `task reload` reconstruit l'API et le front, `task check` lance les
contrôles statiques. Le [README du golden repo](golden/saas-b2b/README.md) dit tout le reste : profils, sécurité,
dépannage.

## La cible GCP

CELIAN ne déploie rien sur un cloud. La couche [`golden/saas-b2b/gcp/`](golden/saas-b2b/gcp/README.md) est livrée
prête à lancer sur le GCP de l'utilisateur : une racine d'amorçage (bucket de l'état, clé KMS, Workload Identity), un
plan OpenTofu sur chaque PR par un compte en lecture seule, aucun `apply` en CI, et un parcours pour reprendre un
projet ou des ressources qui existent déjà.

La question de charge attendue, posée seulement avec la cible GCP, dimensionne cette couche. `small` garde une base
Cloud SQL dans une seule zone et un réplica de l'API et du front. `medium` passe à deux réplicas de chacun, répartis
entre zones et protégés par un PodDisruptionBudget. `large` ajoute une base en haute disponibilité (`REGIONAL`), qui
coûte deux fois le prix de l'instance. En local, un seul réplica, quoi qu'on réponde.

Sans compte GCP, la preuve est statique : `tofu validate`, conftest, Trivy et `tofu test` avec des providers simulés. Le
guide dit ce qui ne se vérifie qu'au premier `apply` : l'ordre d'activation des API, le délai de propagation des droits,
les quotas.

## Comment il se construit

Une [constitution](.specify/memory/constitution.md) de dix principes fait foi. Rien n'est généré sans être testé. Aucune
version ni aucun fait technique n'est écrit de mémoire : chacun est vérifié à sa source et daté. Aucun secret n'entre
dans le dépôt, et aucune action cloud payante n'a lieu sans accord explicite.

Jusqu'au 2026-12-08, chaque choix structurant passait par un benchmark pondéré, puis par un ADR : 18 benchmarks et 24
ADR. Depuis, sur décision de Lucas, le DSI tranche et note la décision ; un benchmark ne sert plus qu'à un choix coûteux
à défaire, et un ADR garde la trace des choix structurants. Chaque brique du [catalogue](catalog/) porte sa licence, sa gouvernance, son statut et la date de sa dernière vérification. Les
fonctionnalités se spécifient avec Spec Kit.

Le travail est fait par une équipe d'agents Claude Code, un par rôle (produit, architecture, développement,
exploitation, sécurité, coûts, qualité, veille, documentation), pilotés par un agent DSI. Chaque phase se ferme sur une
gate que valide une personne.

| Domaine | Briques |
| :--- | :--- |
| Projet généré | API .NET, front React, Postgres, Valkey, Flux, Keycloak, Mailpit |
| Poste local | kind, Envoy Gateway, miroir de registres zot, Task, redémarrage hors réseau après un premier lancement |
| GCP | GKE Autopilot, Cloud SQL, Memorystore for Valkey, Secret Manager, Config Sync, OpenTofu |
| Chaîne d'approvisionnement | SBOM et scan Trivy, vérification de signature cosign, Betterleaks, conftest, Renovate |
| Générateur | plugin Claude Code, page web locale, CLI Python, Copier, JSON Schema |

## Dépôt

```text
apps/cli/        CLI Python celian : valide la spec, génère le projet et le vérifie
apps/plugin/     plugin Claude Code : skills, lanceur de la CLI, questions et prérequis
apps/web/        page web locale servie par celian web : les mêmes questions, sans API d'IA
.claude-plugin/  place de marché qui publie apps/plugin
blueprints/      modèle Copier du SaaS B2B, avec local/ et gcp/ en dossiers conditionnels
golden/          rendu de référence du blueprint, comparé au rendu en CI
catalog/         une fiche par brique : services par cible, licence, gouvernance, date de vérification
schema/          JSON Schema de la spec projet et du catalogue, avec des exemples
docs/            guide utilisateur, vision, PRD, risques, ADR et benchmarks
specs/           spécifications Spec Kit
scripts/         scripts de la CI, du golden repo, du catalogue et des réglages GitHub
tests/           tests de la CLI, du blueprint, de la matrice et de la CI, benchmarks
.github/         workflows, action de rendu d'une combinaison, ruleset de main
.claude/         sous-agents de l'équipe, un par rôle
```

## Pour aller plus loin

[Guide utilisateur](docs/guide-utilisateur.md) ·
[Feuille de route](ROADMAP.md) ·
[Vision](docs/vision.md) ·
[PRD du MVP](docs/prd-mvp.md) ·
[Risques](docs/risques.md) ·
[ADR](docs/adr/) ·
[Benchmarks](docs/benchmarks/) ·
[Golden repo](golden/saas-b2b/README.md) ·
[Brief d'origine](docs/brief-v1.0.md)

## Licence

Code sous licence Apache-2.0, voir [LICENSE](LICENSE).
