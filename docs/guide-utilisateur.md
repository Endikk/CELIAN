# Guide utilisateur de CELIAN

Ce guide s'adresse à une personne qui ne connaît pas CELIAN mais connaît son propre projet. Elle répond à un entretien
d'une dizaine de questions et repart avec le dépôt de ce projet : une architecture sous forme de code, qui démarre sur
son poste et se déploie sur son GCP. Le guide suit le parcours dans l'ordre. Pour le détail d'une commande, il renvoie
aux README du [plugin](../apps/plugin/README.md), de la [page locale](../apps/web/README.md) et de la
[CLI](../apps/cli/README.md).

## Ce que l'on obtient

Un dépôt Git, généré depuis le seul blueprint du MVP, le SaaS B2B : une API .NET, un front React, Postgres et un cache.
Il porte les manifestes Kubernetes, un cluster kind pour le poste qui démarre par `task up`, et, si vous choisissez la
cible GCP, le code OpenTofu de cette cible. S'y ajoutent une CI GitHub Actions et les conventions Git du projet :
Conventional Commits vérifiés par commitlint, hooks pre-commit avec détection de secrets, Renovate, release-please, un
`.github/CODEOWNERS` rempli depuis l'entretien et un ruleset de la branche principale décrit en code.

Le dépôt explique aussi ses choix. Chaque réponse qui change l'architecture a son ADR dans `docs/adr/`, et
`docs/architecture.md` décrit le projet en diagrammes C4, écrits en Mermaid depuis la spec. Deux fichiers gardent
l'origine du rendu : `celian.spec.yaml`, la spec de vos réponses, et `celian.lock.yaml`, qui note le commit du
blueprint, l'empreinte et la date du catalogue.

Le code applicatif se limite à l'exemple du blueprint, un écran Notes qui écrit en base et relit par le cache. Votre
métier, c'est vous qui l'écrivez. Le dépôt ne livre pas de fichier de licence, et sa documentation est en français.

Le but du MVP est de tenir en moins de 15 minutes, du lancement de la commande à une CI verte, mesuré en profil
standard à un débit de 10 Mbit/s ([PRD, section 7](prd-mvp.md#7-critère-dacceptation-global)). Le premier passage des
vérifications télécharge beaucoup, et sur un poste ou un réseau plus lent il dépasse ce délai.

## Le poste

Le parcours complet demande quinze outils : `git`, `pre-commit`, Betterleaks, Task, conftest, kubeconform, Kustomize,
kubectl, OpenTofu (`tofu`), Trivy, `docker`, kind, `openssl`, `awk` et `gh`. Le [tableau du README](../README.md#prérequis)
dit à quelle étape sert chacun et donne sa page d'installation officielle.

Vous n'avez pas à les vérifier à la main. Avant la première question, `celian doctor` les cherche sur le `PATH` et
arrête l'entretien tant qu'il en manque un. Il imprime une ligne `missing:` par outil absent, avec son lien. Pour les
sept outils dont le projet fige la version (Task, conftest, kubeconform, Kustomize, OpenTofu, Trivy, Betterleaks), il
donne à la place une seule commande, qui les installe et vérifie la somme SHA-256 de chaque archive. `doctor` ne lance
aucun outil, donc ne lit aucune version : une version qui ne convient pas se voit plus tard, aux vérifications.

Trois points comptent en plus de cette liste.

Le moteur de conteneurs d'abord. Sous Linux, le projet demande Docker Engine 28.0.0 ou plus. Sous macOS, aucun moteur
libre n'est encore validé (risque R-26). `task up` demande au moteur de déclarer 3584 Mio de mémoire pour le profil
standard, 2048 Mio pour le lite, et veut les ports 18080 et 18443 libres sur `127.0.0.1`.

Python ensuite : la CLI demande Python 3.12 ou plus récent, avec son module `venv` pour le plugin.

Les comptes, enfin. `gh` doit être connecté à votre compte GitHub pour que le plugin crée le dépôt et pousse ; CELIAN
ne vous demande jamais de jeton. Aucun compte GCP n'est
nécessaire pour générer et vérifier le projet : la couche GCP se vérifie sans compte.

## Les deux entrées

Le plugin et la page locale posent les mêmes questions, écrivent les réponses dans le même fichier,
`celian-answers.yaml`, et lancent la même CLI. Lancez l'un ou l'autre depuis le dossier où vous voulez garder ces
réponses : le projet sera généré à côté.

### Le plugin Claude Code

Il demande Claude Code 2.1.324 ou plus récent. Dans une session :

```text
/plugin marketplace add Endikk/CELIAN
/plugin install celian@celian
/celian:start
```

Cette place de marché suit la branche `main` de CELIAN : les skills et les questions se mettent à jour
à chaque fusion, alors que la CLI suit la version figée du plugin. Une installation figée sur une
version, par une étiquette `plugin-v<version>`, est prévue (ROADMAP, phase 6, point 5).

Le premier appel de la CLI clone CELIAN depuis GitHub et installe ses paquets Python. Il demande le réseau et quelques
minutes, et le skill vous prévient avant. Le skill lit ensuite votre compte GitHub par `gh` pour proposer le dépôt et
les relecteurs ; sans `gh` connecté, ces deux questions restent sans valeur par défaut.

En mode `default`, Claude Code vous demande votre accord avant les commandes. Depuis la version 0.1.4, un hook laisse
passer sans demande les seules réponses de l'entretien. `doctor`, la génération, les ADR, les vérifications et la
livraison gardent leur demande.

Une limite de la version publiée. Le plugin 0.1.4 lance la CLI au commit `84bdf8ac` de CELIAN, d'avant quatre
changements de `main` : le nom « Local » de la cible locale, la question de charge attendue, la description posée après
les choix d'architecture et les propositions de réponses de la page locale. Il les aura à sa prochaine version. D'ici
là, la page locale lancée depuis un clone de `main` les a déjà.

### La page locale, `celian web`

Elle ne demande pas Claude Code et n'appelle aucune API d'IA. La CLI s'installe depuis un clone complet de CELIAN, en
mode éditable, parce qu'elle lit le schéma, le catalogue et le blueprint à côté de ses sources :

```bash
git clone https://github.com/Endikk/CELIAN.git
pipx install --editable ./CELIAN/apps/cli
celian web --github-account <votre-compte>
```

`uv tool install --editable ./CELIAN/apps/cli` fait la même chose que la ligne `pipx`. Le compte GitHub est facultatif :
il sert à proposer le dépôt et les relecteurs, et la CLI ne lance pas `gh` pour le trouver.

La commande imprime l'adresse de la page et ouvre le navigateur. Le serveur n'écoute que sur `127.0.0.1`, sur un port
libre, et `Ctrl+C` l'arrête. L'adresse porte après `#` un code qui ne sert qu'une fois : si l'onglet le perd, relancez
`celian web`. Une session commencée dans le plugin se reprend dans la page.

La page diffère du plugin sur trois points. Pour une question libre, elle propose des réponses : d'abord la valeur par
défaut de CELIAN, puis des valeurs tirées de vos réponses précédentes, et « Autre, je l'écris » ouvre le champ. Le texte
des ADR vient de règles écrites à partir de la spec et du catalogue, pas d'une IA : relisez-le, il reste le vôtre. Et
elle ne crée aucun dépôt GitHub : elle fait le premier commit en local et affiche les commandes d'envoi, que vous
lancez.

## L'entretien

Neuf questions au plus, une à la fois. Chacune a une valeur par défaut et dit en une phrase ce que la réponse change.
Aucune ne demande de secret, ni mot de passe ni jeton. La liste fait foi dans
[`apps/plugin/data/questions.yaml`](../apps/plugin/data/questions.yaml) ; la voici dans l'ordre où elle se pose.

1. Où le projet doit-il tourner : Local et GCP (par défaut), Local seul, ou GCP seul. Local veut dire vos machines,
   poste ou serveur, dans un cluster kind pour le développement et les tests. Local seul retire le dossier `gcp/` et
   le code OpenTofu ; GCP seul retire le dossier `local/` et `task up`.
2. Le nom court du projet, tiré par défaut du nom du dossier. Il nomme le namespace et préfixe les ressources. Il tient
   en 3 à 40 caractères, 4 à 20 avec GCP : minuscules, chiffres et tirets, une lettre en premier.
3. Le profil local, standard ou lite, si la cible locale est choisie. Standard ajoute Flux, Keycloak et Mailpit, et
   demande 3584 Mio au moteur. Lite demande 2048 Mio, et l'API y tourne sans authentification.
4. Le dépôt GitHub, sous la forme `compte/nom`. Le projet y est poussé après votre confirmation. Sur GCP, Config Sync
   lit ce dépôt ; hors GCP, la réponse peut rester vide.
5. Les relecteurs du code, de 1 à 10 comptes `@compte` ou équipes `@org/équipe`. Ils entrent dans `.github/CODEOWNERS`,
   dont la relecture est exigée sur la branche principale.
6. L'identifiant du projet GCP où vous lancerez OpenTofu, `<nom>-prod` par défaut. Le code vise ce projet ; CELIAN n'y
   crée rien.
7. La région GCP, `europe-west9` par défaut. Le cluster, la base, le cache et le registre y tournent : elle fixe la
   résidence des données. La page locale propose une courte liste de régions européennes, chacune avec son lieu.
8. La charge attendue sur GCP, détaillée plus bas : `small` par défaut, `medium` ou `large`.
9. Le projet en une ligne, 200 caractères au plus. Elle devient l'en-tête du README du projet. Elle se pose après les
   choix qui fixent l'architecture, et la page locale propose des lignes qui les reprennent.

Les questions 6 à 8 ne se posent qu'avec la cible GCP.

Trois autres questions existent, sur le mode d'hébergement de chaque brique sur GCP : service managé ou composant dans
le cluster. Elles ne s'affichent que si une brique a deux options couvertes par la matrice de validation, ce qui
n'arrive pas au MVP. Chaque brique y est donc managée, et son ADR dit pourquoi.

Une demande hors du MVP, AWS par exemple, reçoit une réponse écrite à l'avance, qui dit ce qui est disponible à la
place. Une réponse refusée l'est avec la règle de son champ, dite en clair. Un entretien interrompu reprend depuis
`celian-answers.yaml` : seules les questions sans réponse se posent de nouveau.

### Ce que change la charge attendue

La réponse devient le champ `load` de la spec. Elle ne change rien en local, où l'API et le front tournent à un seul
réplica.

| Choix | Cloud SQL | API et front | Budget d'interruption et répartition entre zones |
| --- | --- | --- | --- |
| `small` : moins de 50 utilisateurs, une équipe | une seule zone (`ZONAL`) | 1 réplica chacun | non |
| `medium` : de 50 à 250 utilisateurs | une seule zone (`ZONAL`) | 2 réplicas chacun | oui |
| `large` : plus de 250 utilisateurs, ou service critique | haute disponibilité (`REGIONAL`), petits tiers refusés | 2 réplicas chacun | oui |

La haute disponibilité de `large` double le prix de l'instance. Une instance `ZONAL` est hors du SLA de Cloud SQL, et
`large` refuse `db-f1-micro` et `db-g1-small`, que le SLA exclut aussi. Le détail et les sources sont dans le
[guide GCP du projet](../golden/saas-b2b/gcp/README.md#la-charge-attendue--ce-que-chaque-choix-change).

## Après l'entretien

La CLI écrit la spec de travail, `celian-spec.yaml`, et la valide. Le plugin vous la montre et vous demande si vous
voulez changer une réponse avant de générer.

`celian generate` rend ensuite le projet dans un dossier absent ou vide. Le plugin prend `./<nom du projet>` et, si ce
dossier a déjà du contenu, propose un autre nom plutôt que d'écraser. Le projet sort avec un dépôt Git initialisé, sans
commit. Puis viennent les ADR : 2 pour un projet Local seul, 5 pour GCP seul, 6 pour les deux. La CLI en écrit la partie
factuelle, tirée de la spec et du catalogue. Le contexte et les conséquences reviennent à l'agent dans le plugin, aux
règles dans la page locale.

Les vérifications démarrent alors, par `celian check`. Elles contrôlent d'abord les ADR, puis passent les hooks
pre-commit du projet, ses contrôles statiques (`task check`, couche GCP comprise, sans compte), ses tests unitaires
(`task test`, qui construisent des images) et, si le projet a la cible locale, un vrai `task up`. Chaque vérification
affiche son nom, son statut et sa durée. Le projet n'est jamais annoncé prêt avant que tout passe.

Reste la livraison. Dans le plugin, vous lancez vous-même `/celian:deliver <dossier>`. Le skill fait le premier commit
avec les hooks du projet, puis pose une seule question : créer le dépôt GitHub `<compte/nom>` avec vos droits, privé par
défaut, public ou interne au choix, et y pousser `main`. Sans oui clair, rien n'est créé ni envoyé, et le skill vous
donne les deux commandes à lancer quand vous voudrez. La page locale, elle, s'arrête au commit local et affiche ces
commandes.

Une fois le dépôt sur GitHub, lancez une fois `scripts/github/apply-settings.sh`, depuis un terminal où `gh` est
connecté avec un compte administrateur du dépôt. Il pose la fusion en squash seule, les permissions des workflows et le
ruleset qui demande la relecture des propriétaires. Tant qu'il n'a pas tourné, rien n'impose cette relecture. Le
[README du projet](../golden/saas-b2b/README.md#régler-le-dépôt-github) dit ses limites, sur un dépôt privé ou une
équipe d'une seule personne.

## Démarrer en local

Depuis la racine du projet :

```bash
task up
```

`task up` vérifie d'abord le poste, puis crée le cluster kind, le miroir de registres, la passerelle, la base, le cache,
l'API et le front, et attend que tout réponde. Le profil se choisit sur la mémoire que déclare le moteur ;
`PROFILE=lite task up` force le profil lite. Relancé, il reprend l'environnement sans rien recréer, données comprises.

Tout écoute sur `127.0.0.1`. Ouvrez `http://localhost:18080/` pour l'écran Notes, et `http://localhost:18080/api/readyz`
pour l'état de la base et du cache. Tapez bien `localhost` : la passerelle répond 404 à une adresse IP. En profil
standard, Mailpit est sous `/mail/` et la console Keycloak sous `/admin/`. Leurs identifiants sont tirés au hasard par
`task up`, et `task access` les affiche. Lancez-la vous-même dans votre terminal, jamais pendant un partage d'écran.

Le premier démarrage tire les images et prend du temps. Sur le poste de mesure de CELIAN, le 2026-12-01, en Wi-Fi et
cache de construction rempli, le profil lite a démarré à froid en 225 et 262 s, le standard en 813 et 940 s. Ces durées
dépendent du poste et du réseau.

`task down` retire le cluster et garde le miroir. `task reload` reconstruit l'API et le front après un changement de
code. `task check` et `task test` rejouent les contrôles statiques et les tests unitaires. La
[page du blueprint](../golden/saas-b2b/docs/blueprint.md) dit le reste, profils, sécurité et visite guidée compris.

## La cible GCP

CELIAN ne déploie rien sur GCP. Ni la CI du projet ni un agent ne lancent d'apply : vous déployez vous-même, depuis
votre terminal, sur votre projet et votre facture. Le dépôt livre ce qu'il faut pour le faire, et le
[guide `gcp/README.md` du projet](../golden/saas-b2b/gcp/README.md) donne l'ordre et les commandes.

Trois racines OpenTofu se lancent dans cet ordre : `gcp/bootstrap/` (bucket de l'état, clé Cloud KMS, identité de la
CI), `gcp/budget/` (alerte budget), puis `gcp/envs/prod/` (réseau, GKE Autopilot, Cloud SQL, Memorystore, Secret
Manager, Config Sync). Chaque `tofu apply` crée des ressources payantes : fixez le budget d'abord, et lisez chaque plan
avant de l'accepter.

Si votre projet GCP a déjà un réseau, un cluster, une instance Cloud SQL ou les secrets de la pile, le guide décrit deux
voies dans sa section [« Projet existant »](../golden/saas-b2b/gcp/README.md#projet-existant) : réutiliser l'objet sans
le gérer, par les entrées `existing_*`, ou le reprendre en gestion par un bloc `import`.

Le workflow `gcp-plan.yml` lance un `tofu plan` en lecture seule sur chaque PR, après l'approbation d'un relecteur, et
jamais d'apply. Sur un dépôt privé en offre GitHub Free, les environnements GitHub ne se configurent pas : n'activez pas
ce workflow, et lancez le plan depuis votre terminal. Le guide dit pourquoi.

Rien du dépôt n'a tourné contre Google Cloud. Les contrôles prouvent la forme du code, pas son effet. Le premier apply
vous dira ce qui ne se prouve pas sans lui : l'ordre d'activation des API, le délai de propagation des droits IAM et les
quotas de votre région.

## Recevoir les correctifs du blueprint

Le projet suit son blueprint. Une nouvelle version de CELIAN peut lui apporter des correctifs, sans repasser par
l'entretien : les réponses sont recalculées depuis `celian.spec.yaml`.

Dans le plugin, lancez `/celian:update <dossier>` sur un projet qui a au moins un commit et un arbre propre. Le projet
passe au commit de CELIAN que porte le plugin, puis les vérifications repartent. La mise à jour n'est pas committée :
vous la relisez et la committez vous-même. Si des conflits restent, le skill montre chaque fichier et peut proposer une
résolution, qu'il n'applique qu'avec votre accord, fichier par fichier.

Sans le plugin, `celian update <dossier>` fait la même chose depuis votre clone de CELIAN, vers le commit où se trouve
ce clone, puis `celian check <dossier>` relance les vérifications. Un `copier update` lancé à la main reste possible,
mais hors des garanties de CELIAN.

Votre `README.md` n'est pas écrasé par une mise à jour. `docs/architecture.md` et `docs/blueprint.md` appartiennent au
blueprint et suivent ses mises à jour : n'y écrivez pas. Un projet généré par le plugin 0.1.0 à 0.1.2 et déjà appliqué
sur GCP ne se met pas à jour sur sa partie `gcp/` : la 0.1.3 a renommé les ressources en `<projet>-<env>-<brique>`, et
le plan remplacerait des objets que rien ne protège, secrets et dépôt d'images compris. Le guide GCP du projet le
détaille dans sa section « Migrer un état de `gcp/tofu` ».

## En cas d'échec

Chaque commande de CELIAN rend un code qui dit qui doit agir. 1 : une correction de l'agent ou la vôtre, comme une spec
refusée ou un ADR en écart. 2 : l'environnement du poste. 3 : une personne doit décider.

Un outil manque au lancement. `doctor` nomme chaque outil absent avec son lien, ou donne la commande `install:` pour
ceux dont le projet fige la version. Installez-les, mettez leur dossier sur le `PATH`, et relancez.

Une vérification rend le code 2. Rien n'est à corriger dans le projet : un outil manque ou n'a pas la bonne version (le
rapport donne alors la commande d'installation), le moteur de conteneurs est arrêté, un port est pris, ou un délai est
dépassé. Réglez le poste et relancez la vérification. Un nouveau passage sur le même arbre ne coûte pas de correction.

Une vérification rend le code 1. Seul un ADR est en écart. Dans le plugin, l'agent corrige le texte entre ses marques et
relance, trois corrections au plus après le passage initial.

Une vérification rend le code 3. CELIAN s'arrête et vous décidez. Trois raisons existent. `blueprint` désigne un
défaut du blueprint, pas de votre projet. `limit` signifie que les trois corrections sont épuisées. `outside_zone`
signale un fichier changé hors de la zone de l'agent, qui ne touche qu'aux ADR de `docs/adr/` et, avec votre accord, à
`celian.spec.yaml` : un `.env` créé dans le projet suffit à le déclencher. Le journal complet de chaque outil est dans
`.git/celian/logs/` du projet. Il peut contenir une valeur qu'un outil a imprimée.

`task up` refuse de démarrer. Chaque refus dit ce qu'il a trouvé et ce qu'il attend, et rien n'est créé avant lui. La
section [« Dépannage »](../golden/saas-b2b/docs/blueprint.md#dépannage) de la page du blueprint reprend chaque message
avec son remède : moteur qui ne répond pas, mémoire déclarée sous le seuil du profil, port 18080 ou 18443 occupé,
version de kind ou de kubectl hors de la plage.

Le lanceur du plugin s'arrête sur un clone modifié. Supprimez le dossier `repo/` de ses données, sous
`~/.claude/plugins/data/` : l'appel suivant clone de nouveau.

Un apply sur GCP échoue sur une API ou un droit juste après leur création. Dans la minute qui suit l'apply de
`gcp/bootstrap/`, un 403 vient du délai de propagation des droits, pas du code : relancez. Le guide GCP du projet liste dans sa dernière section ce qu'il n'a pas pu prouver
sans vrai apply.
