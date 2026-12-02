# ADR-023. Le projet généré porte ses jobs sur kind et un script de réglages que l'utilisateur lance lui-même

| Champ | Valeur |
| --- | --- |
| Statut | proposé, à valider par Lucas à la GATE 3 |
| Date | 2026-12-02 |
| Auteur | [ARCHI], avec [OPS] |
| Décideur | Lucas, en attente (le numéro est proposé, le DSI le confirme à la PR) |
| BENCH lié | aucun : le choix pèse des réglages de dépôt et un coût en minutes, pas des technos à noter ; les faits sont dans [RS-14](../../specs/002-blueprint-spec-cli/research.md) et dans les sources ci-dessous |
| Remplace | aucun ; ferme les écarts 220 et 221 de la spec 001 |

## Contexte et problème

Deux écarts de la spec 001 attendent la phase 3 (FR-020 de la spec 002).

L'écart 220 : `.github/CODEOWNERS` du projet généré nomme le propriétaire, mais la relecture obligatoire des propriétaires n'est pas posée. C'est un réglage du dépôt, que `scripts/github/apply-settings.sh` de CELIAN ne couvre pas pour un projet généré. Dans CELIAN même, `.github/rulesets/main.json` écrit `require_code_owner_review: false`.

L'écart 221 : le texte de l'écart dit que les workflows du projet généré n'ont aucun job sur kind. Ce constat a vieilli. Le golden repo porte déjà `golden/saas-b2b/.github/workflows/e2e.yml`, avec `e2e-lite` et `e2e-standard` (45 minutes au plus chacun), `offline-standard` (60) et `scan-images` (30), et le blueprint les rend quand la cible `local` est choisie (`e2e.yml` est nommé sous condition). Il manque un seul job : `gcp-on-kind`, qui joue E16 (la couche `gcp` sous Config Sync sur un cluster kind) et ne tourne aujourd'hui que dans `.github/workflows/golden-saas-b2b.yml` de CELIAN.

Quatre contraintes pèsent.

- E16 fait lire à Config Sync le commit à tester sur l'hôte Git, en HTTPS et sans identifiant (`spec.git.auth none`, `secretRef` nul, `gcp/tests/e16-configsync-kind.sh`). Sur un dépôt privé, la lecture anonyme échoue.
- Un projet généré peut être privé. Sur un dépôt privé, les minutes de runner se décomptent d'une enveloppe en dollars, puis se facturent à la minute (R-16).
- Un réglage de dépôt demande le droit d'administration. Le dépôt n'existe pas quand CELIAN génère, et CELIAN ne crée aucun dépôt GitHub (CLAUDE.md, critère d'acceptation, précision du 2026-12-01).
- Principe IX : aucun secret dans le dépôt. Principe X : aucune action cloud payante sans accord de Lucas, donc aucun `plan`, `apply` ni `destroy` dans les jobs sur kind, et aucun identifiant cloud (test S17).

## Options considérées

Pas de BENCH : deux questions, sans score.

### Jobs sur kind du projet généré

| Option | Verdict | Raison principale |
| --- | --- | --- |
| Garder `e2e-lite` et `e2e-standard` du golden, ajouter `gcp-on-kind` quand les cibles `local` et `gcp` sont choisies, ignoré quand le dépôt ne se lit pas sans identifiant | retenue | ferme l'écart 221 avec un seul job de plus, sans identifiant, et dit pourquoi il saute sur un dépôt privé ; les deux cibles, parce que E16 lit la couche locale (voir la décision) |
| Aucun job sur kind dans le projet généré, E16 reste dans la CI de CELIAN | écartée | l'utilisateur ne verrait jamais la couche `gcp` jouée sur son propre dépôt, alors que le projet doit marcher chez lui |
| `gcp-on-kind` toujours actif, avec un jeton de lecture pour le dépôt privé | écartée | un jeton stocké dans les secrets du dépôt, que le projet n'a pas à demander (principe IX), et un test E16 qui n'a pas été écrit pour une lecture authentifiée |
| Runner auto-hébergé pour sortir des minutes facturées | écartée | le tarif d'un runner auto-hébergé n'est pas établi (voir Sources), et un runner persistant sur le PC de l'utilisateur sort du « une commande pour démarrer » |
| Installer kind par une action tierce plutôt que par `tests/tools/install.sh` | écartée | le projet généré n'a besoin d'aucune action tierce pour kind : le script vérifie chaque binaire contre `tests/tools/SHA256SUMS` |

### Relecture obligatoire des propriétaires

| Option | Verdict | Raison principale |
| --- | --- | --- |
| Un script de réglages dans le projet généré, avec son ruleset en JSON, que l'utilisateur lance avec ses droits ; le README le dit | retenue | le réglage est du code relisible, rejouable, et reste à la main de l'utilisateur (RS-14, décision proposée) |
| Un texte seul dans le README | écartée | rien ne contrôle que le réglage existe, et la relecture reste facultative sans que personne le sache |
| Un workflow du projet qui pose le réglage | écartée | il faudrait un identifiant d'administration dans les secrets du dépôt (principe IX), et un workflow qui s'accorde des droits sur son propre dépôt |
| CELIAN pose le réglage à la génération | écartée | le dépôt n'existe pas encore, et CELIAN ne crée aucun dépôt ni ne détient les droits de l'utilisateur |

## Décision

Le projet généré garde `e2e-lite` et `e2e-standard` tels que le golden les livre, et gagne un job `gcp-on-kind` rendu quand la spec choisit les deux cibles, `local` et `gcp`, et non `gcp` seule : E16 lit `local/kind/cluster.yaml` et les CRD de Gateway API de la couche locale (`local/vendor/gateway-api/`), et `tests/tools/install.sh` prend la version de kind dans `local/scripts/lib/preflight-checks.sh`, donc un rendu `gcp` seul ne peut pas le jouer. Ce job lance E16 avec le commit de la PR, sans identifiant cloud ni jeton. Il sonde d'abord ce dont E16 a besoin, une lecture du dépôt sans identifiant (`git ls-remote` avec `GIT_TERMINAL_PROMPT=0`, avant tout checkout), plutôt que de lire une propriété de visibilité que la page des charges utiles de webhook ne documente pas pour ces événements. Si la sonde échoue, ce qui est le cas d'un dépôt privé, il saute E16 et l'écrit dans le journal du run. Il vit dans un workflow à part, pas dans `gcp-plan.yml` : ce dernier porte `id-token: write` pour le `plan`, et le job sur kind ne doit voisiner d'aucune permission cloud. Les trois jobs sont couverts par S17, qui refuse tout identifiant cloud et tout `plan`, `apply` ou `destroy` dans un workflow sur kind.

Le projet généré reçoit aussi `scripts/github/apply-settings.sh`, sur le modèle de celui de CELIAN, et `.github/rulesets/main.json`, rendu selon les cibles (les contrôles requis nomment seulement les jobs que le rendu porte). Le ruleset écrit `require_code_owner_review: true`. L'utilisateur lance le script avec un compte qui a les droits d'administration du dépôt, hors CI. Le README du projet dit quand le lancer (après avoir créé le dépôt et poussé le premier commit) et ce qu'il pose : fusion en squash, permissions de workflow en lecture, approbation des contributeurs externes, ruleset.

Si GitHub répond par un refus à la lecture des rulesets (dépôt privé sans plan qui les accepte), le script le dit et imprime le réglage à poser dans l'interface, au lieu de passer sous silence l'absence de relecture obligatoire. Le script ne contient aucun jeton, il appelle `gh` avec la session de l'utilisateur.

Le projet généré ne pose pas lui-même ses réglages, pour trois raisons. Le dépôt n'existe pas à la génération, et CELIAN n'en crée aucun. Un réglage de dépôt demande le droit d'administration, que seul l'utilisateur détient : un workflow qui le porterait imposerait un secret d'administration au dépôt. Et c'est le choix déjà fait pour CELIAN, où Lucas lance `scripts/github/apply-settings.sh` lui-même, hors session d'agent.

Portée : cibles `local` et `gcp` du MVP. Ne sont pas décidés ici : les durées des jobs, qui restent celles du golden, et un éventuel déclenchement sur label ou par filtre de chemins.

## Conséquences

### Positives

- L'écart 221 se ferme avec un job, et l'écart 220 avec un script que les tests de T100 vérifient : présent, accepté par shellcheck, sans jeton.
- La relecture des propriétaires devient un réglage versionné, rejouable après `copier update`, au lieu d'une phrase de README.
- Un projet privé n'échoue pas sur un job conçu pour un dépôt public : il saute et le dit.

### Négatives

- Sur un dépôt privé, la couche `gcp` n'est jouée sur kind par aucun job du projet généré. Le contrôle reste dans la CI de CELIAN, qui est publique. Cette perte est écrite dans le README du projet.
- Un projet à la cible `gcp` seule n'a aucun job sur kind : E16 demande la couche locale. Sa couche `gcp` n'est jouée sur kind que par la CI de CELIAN.
- Le réglage dépend d'un geste de l'utilisateur. Un projet dont l'utilisateur n'a jamais lancé le script n'a pas la relecture obligatoire, et rien ne le détecte depuis le dépôt.
- Effet de `require_code_owner_review: true` sur un dépôt à une seule personne, propriétaire et auteur des PR : non établi. La page « About code owners » ne dit pas si un propriétaire approuve sa propre PR. Si GitHub l'interdit, l'utilisateur seul se bloque lui-même. Le ruleset de CELIAN garde `false`, sans que le dépôt dise pourquoi. À tester sur un dépôt réel avant la GATE 3.
- Coût des minutes sur un dépôt privé : voir la question pour [FINOPS].

### Question pour [FINOPS] (R-16)

Les durées mesurées de `e2e-lite`, `e2e-standard`, `offline-standard`, `scan-images` et `gcp-on-kind` ne sont pas connues ici : seuls les plafonds `timeout-minutes` le sont. Au plafond, par exécution : 45 + 45 + 60 + 30 + 30 = 210 minutes, soit 1,26 USD au tarif de 0,006 USD la minute d'un runner Linux x64 à deux cœurs. L'enveloppe de GitHub Free est de 12 USD par mois : un peu plus de neuf exécutions au plafond. Les workflows se déclenchent sur chaque PR et chaque push sur `main`, et `e2e.yml` annule les exécutions dépassées (`cancel-in-progress`). Un plafond n'est pas une durée réelle : la mesure vient de `gh run list` sur un projet généré.

Ce que [FINOPS] doit trancher : quelle durée réelle retenir, quel nombre de PR par mois un projet privé doit tenir, et si l'on ajoute un déclenchement sur label ou un filtre de chemins pour `e2e-standard` et `offline-standard`. Le filtre de chemins a un coût : un contrôle requis dont le workflow est filtré reste « Pending » et bloque la fusion (commentaire de `golden-saas-b2b.yml`, RS-17). CELIAN contourne ce piège avec un job `changes` et un job agrégé par profil, que le projet généré n'a pas.

Sur un dépôt public, les runners standard sont gratuits : la question ne concerne que les dépôts privés.

### Effet sur les cibles hors MVP

Aucun. Une cible de plus ajoute son job et sa ligne au ruleset ; rien ici ne les ferme.

## Conformité à la constitution

Vérifiée contre la [constitution](../../.specify/memory/constitution.md) en version 2.0.0.

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | T100 teste le rendu des jobs, l'absence de `plan`, `apply` et `destroy`, le script et ses garde-fous ; E16 est le test que `gcp-on-kind` lance |
| II. Spec abstraite, catalogue concret | respecté | la spec ne nomme ni job ni réglage ; les cibles pilotent le rendu |
| III. L'entretien choisit le mode d'hébergement, open source ailleurs | sans objet | aucune brique de la spec ne change |
| IV. Catalogue traçable | sans objet | aucune entrée de catalogue |
| V. Gouvernance ouverte d'abord | sans objet | aucune techno nouvelle |
| VI. Récent mais éprouvé | respecté | aucune techno nouvelle ; kind et kubectl restent ceux du golden, vérifiés par somme |
| VII. Une commande pour démarrer | respecté | le script de réglages est un geste de dépôt, hors du démarrage sur PC |
| VIII. Aucun fait de mémoire | respecté | chaque fait de GitHub renvoie à une page lue le 2026-12-02 ; les points non établis sont dits |
| IX. Aucun secret dans le dépôt | respecté | aucun jeton ni identifiant dans le script ni dans les jobs ; un jeton de lecture a été écarté pour cette raison |
| X. Aucune dépense cloud sans accord | respecté | aucun `plan`, `apply` ni `destroy` sur kind, aucun identifiant cloud ; les minutes de CI d'un dépôt privé sont posées en question à [FINOPS] |

### Dérogations

Aucune.

## Condition de révision

La décision se rouvre si l'un de ces faits se vérifie :

- GitHub interdit à un propriétaire d'approuver sa propre PR : le ruleset du projet à une personne passe à `false`, ou un contournement est ajouté ;
- E16 sait lire un dépôt privé sans jeton long : `gcp-on-kind` cesse de sauter ;
- la durée mesurée des jobs sur kind épuise l'enveloppe d'un projet privé typique : [FINOPS] retient un déclencheur par label ou par chemin ;
- l'utilisateur oublie le script de façon répétée : un contrôle depuis le dépôt (un job qui lit les réglages) est étudié, sans droit d'écriture ;
- une cible hors MVP est ouverte.

## Points que Lucas doit trancher

1. Confirmer le script de réglages dans le projet généré, plutôt qu'un texte de README.
2. `require_code_owner_review: true` par défaut dans le ruleset du projet généré, alors que celui de CELIAN garde `false` : confirmer, après un essai sur un dépôt réel.
3. `gcp-on-kind` ignoré sur un dépôt privé : accepter la perte de couverture, ou financer un jeton de lecture (écarté ici).

## Sources

Pages lues le 2026-12-02, sauf mention.

| Source | Lue le | Ce qu'elle établit |
| --- | --- | --- |
| <https://docs.github.com/en/billing/concepts/product-billing/github-actions> | 2026-12-02 | « The use of standard GitHub-hosted runners is free: In public repositories » ; enveloppe incluse de 12 USD (Free), 18 USD (Pro), 18 USD (Team) ; « expressed as a monetary amount, not a fixed number of minutes » |
| <https://docs.github.com/en/billing/reference/actions-minute-multipliers> | 2026-12-02 | Linux 2 cœurs x64 : 0,006 USD la minute (`actions_linux`) ; « GitHub rounds the minutes and partial minutes each job uses up to the nearest whole minute » |
| <https://docs.github.com/en/actions/reference/limits> | 2026-12-02 | Un job dure 6 heures au plus ; jobs simultanés sur runners standard : Free 20, Pro 40, Team 60 |
| <https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets> | 2026-12-02 | Avec la relecture des propriétaires exigée, une PR qui touche du contenu d'un propriétaire doit être approuvée par lui avant la fusion. La page ne dit rien des plans ni des jobs sautés |
| <https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners> | 2026-12-02 | Emplacements `.github/`, racine ou `docs/` ; la dernière règle qui correspond l'emporte ; l'approbation d'un seul propriétaire suffit ; la page ne dit pas si un propriétaire approuve sa propre PR |
| <https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens> | 2026-12-02 | `POST`, `PUT` et `DELETE` sur `/repos/{owner}/{repo}/rulesets` et `PATCH /repos/{owner}/{repo}` demandent la permission Administration en écriture |
| <https://docs.github.com/en/actions/reference/workflows-and-actions/contexts> | 2026-12-02 | `github.event` est le contenu complet du webhook ; la page ne cite aucune propriété de visibilité du dépôt (lecture des 100 000 premiers caractères) |
| <https://git-scm.com/docs/git> | 2026-12-02 | `GIT_TERMINAL_PROMPT` à faux : git ne demande rien au terminal, par exemple pour une authentification HTTP. Essai local le même jour : `git ls-remote` sur un dépôt public, sortie 0 ; sur un dépôt absent, sortie 128 et « terminal prompts disabled » |
| `golden/saas-b2b/gcp/tests/e16-configsync-kind.sh` (dépôt) | 2026-12-02 | E16 lit le commit en HTTPS sans identifiant, `auth none`, et lit `local/kind/cluster.yaml` et les CRD de Gateway API de la couche locale |
| `golden/saas-b2b/.github/workflows/e2e.yml`, `gcp-plan.yml` (dépôt) | 2026-12-02 | Quatre jobs et leurs plafonds ; `id-token: write` dans `gcp-plan.yml` |
| `.github/workflows/golden-saas-b2b.yml`, `scripts/github/apply-settings.sh`, `.github/rulesets/main.json` (dépôt) | 2026-12-02 | Job `gcp-on-kind` de CELIAN, script de réglages et ruleset de CELIAN |

Non vérifié, à ne pas citer comme fait :

- la sonde `git ls-remote` de `gcp-on-kind` sur un vrai dépôt privé : essayée le 2026-12-02 sur un dépôt public (sortie 0) et sur un dépôt absent (sortie 128, « terminal prompts disabled »), pas sur un dépôt privé, que GitHub traite sans doute comme un dépôt absent à la lecture anonyme, ce que la documentation lue ne dit pas ;
- l'exécution du workflow `gcp-on-kind.yml` sur GitHub : aucun run n'a eu lieu, seuls actionlint, S17 et les tests de rendu l'ont lu ;
- les plans qui acceptent un ruleset sur un dépôt privé (le script de CELIAN note un refus 403 sur GitHub Free privé, sans source officielle) ;
- le tarif des runners auto-hébergés, les tarifs des runners plus gros, et l'équivalence en minutes de l'enveloppe : les chiffres connus viennent de sites tiers ;
- les durées réelles des jobs sur kind.
