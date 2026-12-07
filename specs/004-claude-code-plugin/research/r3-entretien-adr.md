# R3. Entretien, spec v1, critères d'hébergement et ADR du projet généré

[ARCHI], 2026-12-05. Recherche en lecture seule pour le plan de la spec 004.
Les chemins sont relatifs à la racine du worktree de la spec 004
(`scratchpad/p5/spec`), fichiers au niveau de `main`. Une référence `fichier:N`
renvoie à la ligne N de ce fichier. Abréviations : `schema` pour
`schema/spec.schema.json`, `spec004` pour `specs/004-claude-code-plugin/spec.md`,
`PRD` pour `docs/prd-mvp.md`, `blueprint.md` pour
`blueprints/saas-b2b/docs/blueprint.md.jinja`, `inventory` pour
`blueprints/saas-b2b-inventory.yaml`.

## 1. Correspondance entre l'entretien et la spec v1

### 1.1 Chaque champ de la spec

La spec v1 refuse toute clé inconnue à chaque niveau (`schema`:7, ADR-021:38).
Une réponse qui n'a pas de champ ne peut donc pas y entrer.

| Champ | Origine | Défaut proposé | Condition | Source |
| --- | --- | --- | --- | --- |
| `schema_version` | constante | `1` | toujours | `schema`:10-13 ; ADR-021:36 |
| `targets` | question Q01 | `[local, gcp]` | toujours | `schema`:52-62 ; `cli/src/celian/combinations.py`:21-29 (cinq combinaisons) |
| `project.name` | question Q02 | nom du dossier courant mis au motif (minuscules, tirets), sinon `mon-projet` | toujours ; 4 à 20 caractères si `gcp` | `schema`:20-26, 145-149 |
| `project.description` | question Q03 | `Application SaaS B2B {name}.` | toujours | `schema`:27-30, 157-163 |
| `profile` | question Q04 | `standard` | seulement si `local` est dans `targets` ; interdit sinon | `schema`:63-67, 129-136 |
| `project.repository` | question Q05 | `{compte}/{name}` | toujours posée ; obligatoire avec `gcp`, peut rester vide sinon | `schema`:43-50, 145-147 ; `specs/002-blueprint-spec-cli/golden-inventory.md`:93 (absent, le rendu garde `OWNER/REPO`) |
| `project.owners` | question Q06 | `["@{compte}"]`, compte tiré de `repository` | toujours | `schema`:31-42 ; `specs/002-blueprint-spec-cli/research.md`:185 (`@username` ou `@org/team-name`) |
| `gcp.project_id` | question Q07 | `{name}-prod` | seulement si `gcp` | `schema`:74-81, 137-143 |
| `gcp.region` | question Q08 | `europe-west9` (valeur de la spec du golden) | seulement si `gcp` | `schema`:82-88 ; `schema/examples/valid/golden.yaml`:13 |
| `components.database`, `.cache`, `.gateway`, `.secrets` | constantes | `postgres`, `redis`, `gateway-api`, `kubernetes-secret` | toujours | `schema`:97-112 ; ADR-021:40 et 78 (« l'énumération est un contrat, pas un choix ») |
| `hosting.<brique>.mode` | déduite par la CLI (règle de la section 2) | `managed` pour les quatre briques aujourd'hui | seulement si `gcp` ; une entrée par brique de `components` | `schema`:115-126, 164-172 ; `cli/src/celian/resolve.py`:222-233 |
| `hosting.<brique>.reason` | déduite, phrase prise dans un gabarit versionné | voir 2.3 | seulement si `gcp` | `schema`:173-177 ; `schema/examples/valid/golden.yaml`:19-31 |

Réponses qui n'entrent pas dans la spec, faute de champ : le compte GitHub (il
ne sert qu'aux défauts de Q05 et Q06) et les critères d'hébergement H1 à H3.
Elles vivent dans le fichier de réponses (FR-017, `spec004`:194), et les
critères sont recopiés dans le texte des ADR d'hébergement (US-014,
`PRD`:391-395).

Trois éléments de la liste candidate du PRD (`PRD`:130-135) n'ont pas de champ
dans la spec v1 ni de réponse dans `copier.yml`:34-85 :

- **licence du projet** : le blueprint ne livre aucun fichier de licence (aucun
  `LICENSE*` sous `golden/saas-b2b/`) ;
- **plafond de l'alerte budget** : `golden/saas-b2b/gcp/budget/variables.tf`:1-4
  écrit qu'aucun montant n'est choisi dans le dépôt, et que S15 refuse un défaut
  sur les variables du montant (R-05). L'entretien ne peut pas l'écrire sans
  casser ce contrôle ;
- **langue de la documentation** : décidée comme question de l'entretien, en
  français par défaut (`PRD`:602, Q4), mais tout le texte du blueprint est en
  français et la spec n'a pas de champ.

### 1.2 Parcours par défaut proposé

Les cibles passent en premier, parce que la borne de `project.name` en dépend
(4 à 20 caractères avec `gcp`, `schema`:148).

| # | Id | Texte | Défaut | Ce que la réponse change | Champ | Condition |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `targets` | Où le projet doit-il tourner : PC et GCP, PC seul, ou GCP seul ? | PC et GCP | PC seul : aucun dossier `gcp/` ni code OpenTofu. GCP seul : aucun dossier `local/` ni `task up`. Les deux : les deux couches (`specs/002-blueprint-spec-cli/spec.md`:61-63). | `targets` | toujours |
| 2 | `project_name` | Nom court du projet ? | dossier courant mis au motif, sinon `mon-projet` | Il devient le namespace, le préfixe des ressources et le nom des clients d'identité (`inventory`:40) ; sur GCP, 4 à 20 caractères. | `project.name` | toujours |
| 3 | `project_description` | Le projet, en une ligne ? | `Application SaaS B2B {name}.` | La ligne d'en-tête du README du projet (`inventory`:151). | `project.description` | toujours |
| 4 | `profile` | Profil de l'environnement local : standard ou lite ? | `standard` | Standard ajoute Flux, Keycloak et Mailpit et demande 3584 Mio au moteur ; lite demande 2048 Mio, et l'API y tourne sans authentification (`blueprint.md`:135, 207-210). | `profile` | `local` dans `targets` |
| 5 | `repository` | Dépôt GitHub qui recevra le projet, sous la forme compte/nom ? | `{compte}/{name}` | CELIAN y poussera après votre confirmation ; sur GCP, Config Sync lit ce dépôt (`schema`:44). Laissé vide hors GCP, le README garde le marqueur `OWNER/REPO`. | `project.repository` | toujours ; vide refusé avec `gcp` |
| 6 | `owners` | Qui relit le code : comptes `@compte` ou équipes `@org/équipe` ? | `@{compte}` | Écrits dans `.github/CODEOWNERS`, dont la relecture est exigée sur la branche principale (`inventory`:187). | `project.owners` | toujours |
| 7 | `gcp_project_id` | Identifiant du projet GCP où vous lancerez OpenTofu ? | `{name}-prod` | Le projet que le code OpenTofu vise ; CELIAN n'y crée rien (`PRD`:509-518). | `gcp.project_id` | `gcp` dans `targets` |
| 8 | `gcp_region` | Région GCP ? | `europe-west9` | Le cluster, la base, le cache, les secrets et le registre tournent dans cette région : elle fixe la résidence des données (`golden/saas-b2b/gcp/tofu/cluster.tf`:46, `database.tf`:13, `cache.tf`:24, `secrets.tf`:40, `registry.tf`:7). | `gcp.region` | `gcp` dans `targets` |
| 9 | `hosting_compliance` | Une règle de conformité ou de souveraineté interdit-elle de confier les données du projet à un service managé de Google ? | non | Oui : chaque brique qui a une option auto-hébergée couverte passe dans le cluster. | `hosting.*` (déduit) | `gcp`, et au moins une brique à deux options proposables |
| 10 | `hosting_ops` | Votre équipe exploitera-t-elle elle-même des briques dans le cluster (sauvegardes, montées de version, reprise) : aucune, seulement celles sans état, ou toutes ? | aucune | Aucune : tout reste managé. Sans état : seul le cache peut passer dans le cluster. Toutes : la question suivante tranche. | `hosting.*` (déduit) | même condition que 9 |
| 11 | `hosting_priority` | Qu'est-ce qui pèse le plus : moins d'exploitation, ou moins de dépendance à Google ? | moins d'exploitation | Moins de dépendance : les briques que l'équipe sait exploiter passent dans le cluster. | `hosting.*` (déduit) | condition de 9, et `hosting_ops` différent d'aucune |

Décompte en acceptant chaque défaut (PC et GCP) : 8 questions aujourd'hui, 10
le jour où une brique a deux options proposables (Q11 reste cachée tant que Q10
vaut « aucune »), 11 au plus. PC seul : 6. GCP seul : 7. La relecture de la spec
montrée n'est pas une question.

Deux questions n'ont pas de défaut sûr. Le compte GitHub ne se devine pas
localement sans appel réseau ; l'identifiant GCP est unique au monde et
définitif (`specs/002-blueprint-spec-cli/research.md`:179), et le persona a
déjà son projet (`PRD`:108-109). `{name}-prod` passe le motif mais tombera
rarement juste. Voir la question ouverte O1.

Pour FR-007 (`spec004`:184), chaque réponse garde dans le fichier de réponses
sa provenance, `default` ou `user`. Un défaut dérivé (Q05, Q06, Q07) se
recalcule quand sa source change ; une valeur tapée par le tech lead ne
s'écrase jamais. Une question dont la condition devient fausse voit sa réponse
retirée (cas « PC et GCP » vers « PC seul », `spec004`:167).

## 2. Critères d'hébergement (US-013)

### 2.1 Briques à plusieurs options proposables aujourd'hui

Une option est proposable quand `validation: covered` et `offered: true`
(`catalog/README.md`:49-51, 76-82). Une option `managed` seule peut omettre ces
champs, et la CLI la compte alors couverte et proposée
(`cli/src/celian/catalog.py`:68-78, 177-178).

| Brique | Options sur `gcp` | Proposables | Source |
| --- | --- | --- | --- |
| `database` | Cloud SQL for PostgreSQL (`managed`, couverte, proposée) ; CloudNativePG (`oss`, non couverte, non proposée) | 1 | `catalog/database.yaml`:41-64, 67-91 |
| `cache` | Memorystore for Valkey (`managed`, couverte, proposée) ; chart Helm valkey (`oss`, non couverte, non proposée) | 1 | `catalog/cache.yaml`:61-77, 113-139 |
| `gateway` | contrôleur Gateway de GKE (`managed`, seul) | 1 | `catalog/gateway.yaml`:46-58 |
| `secrets` | Secret Manager (`managed`, seul) | 1 | `catalog/secrets.yaml`:49-62 |

Aucune brique de la spec n'a deux options proposables. Les briques déduites de
la cible (`cli/src/celian/resolve.py`:175-182) n'ont pas de ligne `hosting`.
Conséquence directe de US2, scénario 4 (`spec004`:68) et de US-013
(`PRD`:377-379) : aujourd'hui, l'entretien ne pose aucune question
d'hébergement, et la CLI écrit les quatre entrées avec la raison R0. Le chemin
à deux options ne se prouve qu'avec un catalogue de test, comme le fait déjà
`schema/examples/invalid/option-not-offered.yaml`:3 (`# catalog:
database-not-offered`).

### 2.2 Huit critères en trois questions

| Critère de la constitution (`.specify/memory/constitution.md`:49-53) | Où il est pesé |
| --- | --- |
| Charge d'exploitation | Q10 `hosting_ops` |
| Compétences de l'équipe | Q10 `hosting_ops` |
| Niveau de service attendu | Q10 : une équipe qui n'exploite rien laisse le niveau de service au fournisseur |
| Coût | Q11 `hosting_priority` |
| Portabilité et dépendance au fournisseur | Q11 `hosting_priority` |
| Conformité et souveraineté | Q09 `hosting_compliance` |
| Résidence des données | Q08 `gcp_region` : dans le blueprint, managé et auto-hébergé vivent dans la même région, donc ce critère ne départage pas les deux modes |
| Volumétrie | constante « démarrage », dimensionnement le plus petit (ENF-05, `PRD`:456-458), écrite dans l'ADR. Aucune règle de bascule par volume tant que [FINOPS] n'a pas relevé les prix (pending `price` de `catalog/cache.yaml`:108-112) : une bascule chiffrée serait inventée |

### 2.3 Règle déterministe, appliquée par la CLI

Pour chaque brique `b` de `components`, avec `O(b)` l'ensemble de ses options
proposables sur `gcp`, la première règle qui s'applique gagne. Chaque brique
porte dans les données de l'entretien un attribut `stateful` : `true` pour
`database` (les données survivent au redémarrage, `blueprint.md`:216), `false`
pour `cache` (« Le cache ne persiste rien sur les deux cibles »,
`blueprint.md`:264).

| Règle | Condition | Mode | Raison écrite dans `hosting.<b>.reason` |
| --- | --- | --- | --- |
| R0 | une seule option dans `O(b)`, Q09 à non | celui de l'option | `Seule option couverte par la matrice de validation de CELIAN sur GCP.` |
| R0c | une seule option dans `O(b)`, `managed`, Q09 à oui | `managed` | `Seule option couverte sur GCP ; la contrainte de conformité déclarée n'est pas tenue pour cette brique.` |
| R1 | Q09 à oui | `self-hosted` | `Contrainte de conformité déclarée : les données restent dans le cluster du projet, hors service managé.` |
| R2 | Q10 à aucune | `managed` | `L'équipe n'exploitera aucune brique elle-même : service managé, exploité par le fournisseur.` |
| R2b | Q10 à sans état, `b` avec `stateful: true` | `managed` | `L'équipe n'exploite que des briques sans état, et celle-ci garde des données : service managé.` |
| R3 | Q11 à moins de dépendance | `self-hosted` | `Équipe prête à exploiter et priorité à la portabilité : composant libre dans le cluster.` |
| R4 | sinon | `managed` | `Équipe capable d'exploiter, mais priorité à moins d'exploitation : service managé.` |

Chaque raison tient sur une ligne de moins de 200 caractères, sans blanc en
bord (`schema`:157-163), et la CLI refuse déjà le saut de ligne final
(ADR-021:50). Le mode retenu est toujours dans `O(b)` par construction : la
règle ne peut pas proposer une option non couverte (FR-006,
`spec004`:183). R0c déclenche un avertissement dans l'entretien, que le tech
lead confirme, et une conséquence négative dans l'ADR. Q10 à « sans état » avec
Q11 à « moins de dépendance » donne le cas hybride que US-013 tient pour normal
(`PRD`:375-376) : cache dans le cluster, base managée.

Tests à prévoir : une table exhaustive des 12 combinaisons de réponses (2 x 3
x 2) croisée avec les ensembles d'options d'un catalogue de test ; pour chaque
cas, le mode, la raison, et l'appartenance du mode à `O(b)`. Un second test
compare les options proposées par l'entretien aux champs `validation` et
`offered` du vrai catalogue (`PRD`:379).

## 3. Champs qui demandent un ADR (FR-013)

### 3.1 Liste proposée

| Pointeur de la spec | ADR du projet | Présent quand |
| --- | --- | --- |
| `/targets`, avec `/gcp/region` dans le même ADR | `ADR-001-targets.md` | toujours |
| `/profile` | `ADR-002-local-profile.md` | `local` |
| `/hosting/database` | `ADR-003-database-hosting.md` | `gcp` |
| `/hosting/cache` | `ADR-004-cache-hosting.md` | `gcp` |
| `/hosting/gateway` | `ADR-005-gateway-hosting.md` | `gcp` |
| `/hosting/secrets` | `ADR-006-secrets-hosting.md` | `gcp` |

Nombre d'ADR par combinaison : PC seul 2, GCP seul 5, PC et GCP 6. Le numéro
est fixé par champ, pour qu'une régénération ne renumérote rien ; un trou
(pas d'ADR-002 en GCP seul) est voulu.

Sans ADR de projet : `schema_version`, `project.name`, `project.description`,
`project.owners`, `project.repository`, `gcp.project_id` (des identifiants,
sans option à défendre) et `components.*` (une valeur unique, choix imposé par
le blueprint, déjà expliqué par les ADR de CELIAN). La région n'a pas d'ADR
propre : le catalogue ne porte aucun fait sur les régions, et l'agent n'aurait
aucune source pour écrire autre chose que la valeur et son effet.

Écart à arbitrer : FR-013 demande un ADR « pour chaque brique dotée d'un mode
d'hébergement » (`spec004`:190), donc quatre sur GCP ; US-014 n'en demande que
« pour chaque brique dont l'entretien a eu plusieurs options » (`PRD`:391),
donc zéro aujourd'hui. Je recommande FR-013 : le tech lead doit pouvoir dire
pourquoi la base est managée même quand c'est la seule option couverte, et
l'ADR montre alors l'option écartée et pourquoi elle n'est pas proposée.

### 3.2 Modèle d'un ADR de projet

En-tête YAML, puis les sections du gabarit de CELIAN (`docs/adr/TEMPLATE.md`)
réduites à ce qu'un projet sait remplir :

```markdown
---
celian_adr: 1
spec_fields: ["/hosting/database"]
---

# ADR-003. La base de données est managée sur GCP

| Champ | Valeur |
| --- | --- |
| Statut | accepté |
| Date | AAAA-MM-JJ de la génération |
| Origine | entretien CELIAN, spec `celian.spec.yaml` |

## Contexte
## Options considérées
## Décision
## Conséquences
## Sources
```

| Section | Contenu | Vient de |
| --- | --- | --- |
| En-tête YAML | `spec_fields`, la liste des pointeurs couverts | liste de 3.1, versionnée avec les questions |
| Titre, tableau d'en-tête | décision à la voix active, statut, date | spec (mode), CLI (date) |
| Contexte | réponses de l'entretien qui ont pesé (Q09 à Q11, volumétrie de démarrage), combinaison de cibles | fichier de réponses, texte de l'agent |
| Options considérées | une ligne par option `gcp` de la brique, proposable ou non : service, type, licence (`oss`) ou fournisseur (`managed`), gouvernance (`model` et `body`), `verified_on`, couverte et proposée, verdict | `catalog/<brique>.yaml`, champs décrits par `catalog/README.md`:28-51 |
| Décision | mode et raison, recopiée mot pour mot depuis `hosting.<b>.reason` | spec |
| Conséquences | positives, négatives, champs ouverts de l'option retenue | `pending` du catalogue (déjà listé par la résolution, `resolve.py`:293-307), texte de l'agent |
| Sources | chaque `sources[].url` avec `read_on` et `establishes`, et le lien vers l'ADR de CELIAN cité par `decisions.adr` | catalogue |

Proposition : la CLI rend un squelette qui porte tout ce qui est déterministe
(en-tête YAML, titre, tableau d'options, décision, sources), et l'agent n'écrit
que le contexte et les conséquences. L'agent ne paraphrase alors aucun fait du
catalogue, et le test de 4 peut comparer ces faits au catalogue.

Deux manques pour ce modèle :

- `celian.lock.yaml` ne garde que `brick`, `target`, `mode`, `service`,
  `version`, `verified_on` et `companions` (`cli/src/celian/generate.py`:154-172) :
  ni licence, ni gouvernance, ni sources. Il faut une sortie de la CLI qui les
  donne ;
- la CLI lit `catalog/` du dépôt local (`cli/src/celian/cli.py`:73), et le
  verrou ne garde que `blueprint_sha` (`generate.py`:156). Un lien de source vers
  le catalogue à ce commit peut montrer un autre état que celui lu. ENF-06
  demande la version du catalogue (`PRD`:467-469) : à ajouter au verrou.

### 3.3 Où vivent les ADR du projet

Dans `docs/adr/` du rendu. Le blueprint n'en livre aucun aujourd'hui : son
dossier `docs/` ne contient que `architecture.md.jinja` et `blueprint.md.jinja`.
Les choix imposés par le blueprint renvoient aux ADR de CELIAN par lien, à un
commit fixe (`blueprint.md`:11 et 391). US-010 demande des ADR « livrés et
maintenus avec lui » (`PRD`:324-325) : le lien en tient lieu, écart à faire
valider par le DSI.

Copier ne touche pas un fichier absent du modèle, donc `copier update` laisse
ces ADR en place. Si le blueprint livre un jour ses propres ADR, il les range
dans un sous-dossier (`docs/adr/blueprint/` par exemple) pour ne jamais heurter
la numérotation du projet. Les hooks du projet s'appliquent aux ADR :
`markdownlint-cli2` et `no-em-dash`
(`blueprints/saas-b2b/.pre-commit-config.yaml.jinja`:53-56, 94-103). C'est sur
eux que joue le défaut injecté de SC-003.

## 4. Test de correspondance (FR-013)

Une commande de la CLI, lancée dans la boucle de validation (FR-009), lit
`celian.spec.yaml` et chaque `docs/adr/ADR-*.md` :

1. Elle calcule les pointeurs attendus depuis la liste versionnée de 3.1 et la
   spec : `/targets` toujours, `/profile` si `local`, `/hosting/<b>` pour chaque
   clé de `hosting`.
2. Elle lit l'en-tête YAML de chaque ADR avec le chargeur strict de la CLI
   (refus des alias, des clés en double, ADR-021:50), et exige une liste
   `spec_fields` non vide.
3. Sens spec vers ADR : chaque pointeur attendu figure dans exactement un ADR.
4. Sens ADR vers spec : chaque pointeur d'un ADR existe dans la spec et fait
   partie des attendus. Un ADR d'hébergement dans un projet PC seul échoue ici.
5. Contenu, pour les ADR d'hébergement : la section Décision contient le mode
   et la raison exacte de la spec ; chaque ligne du tableau d'options porte la
   licence ou le fournisseur, la gouvernance, `verified_on` et l'URL du
   catalogue.

Un échec désigne un fichier que l'agent a écrit, donc la boucle peut le
corriger (FR-010, `spec004`:187). Côté CELIAN, un test par cas rouge : ADR
manquant, ADR en trop, pointeur en double, pointeur inconnu, raison réécrite,
licence changée. Le test tourne dans la CLI, pas dans le projet généré, qui
reste utilisable sans CELIAN (ENF-07, `PRD`:471-475).

L'en-tête YAML ne gêne pas markdownlint : son README dit qu'il ignore par
défaut l'en-tête YAML, TOML ou JSON placé au début du fichier (source externe
1). La version figée dans le projet est markdownlint-cli2 v0.24.2, et j'ai lu
le README de la branche principale de la bibliothèque : à revérifier au plan.
`MD041` est déjà coupé dans le projet (`blueprints/saas-b2b/.markdownlint-cli2.yaml`:9).
GitHub affiche l'en-tête comme un tableau d'après un billet de 2013 (source
externe 2), à revérifier.

## 5. Demandes hors MVP (FR-008)

Sources : `CLAUDE.md`:54-56, `PRD`:482-493, `spec004`:70 et 226,
`.specify/memory/constitution.md`:144-147.

| Demande | Réponse de CELIAN | Ce qu'il propose |
| --- | --- | --- |
| AWS, Azure | Le MVP couvre un PC et GCP seulement ; AWS vient en premier après le MVP. | PC et GCP, PC seul, GCP seul |
| On-prem serveurs, cloud souverain (Talos, RKE2, OVHcloud, Scaleway) | Hors MVP. | PC seul, ou GCP avec la région de son choix |
| Montage hybride cloud et on-prem | Hors MVP (`PRD`:383-384). | Mode par brique sur GCP, quand la matrice couvre deux options |
| Blueprint data, IoT, mobile, SaaS B2B dans une autre stack | Un seul blueprint : SaaS B2B, .NET et React (le BENCH-018 peut changer la stack de l'API, `spec004`:225). | Le blueprint SaaS B2B |
| Agent comparateur intégré | Les choix viennent des ADR de CELIAN, sans comparaison pendant l'entretien. | Le lien vers `docs/adr/` de CELIAN |
| Interface web, application autonome, version hébergée | CELIAN n'existe que comme plugin Claude Code et CLI. | Le plugin |
| Autre CI (GitLab CI, Forgejo Actions) | Le projet généré vit sur GitHub. | GitHub Actions |
| Changer le mode d'une brique déjà déployée | Migration de données hors MVP (`PRD`:490). | Choisir le mode avant le premier apply |
| Auditeur de projets existants, migration de cible, estimation des coûts, pack conformité, Scorecard, site de doc | Idées gardées pour après le MVP (`PRD`:491). | Pour un projet GCP qui existe déjà : la section « Projet existant » de `gcp/README.md` (`blueprint.md`:270), qui reste dans le MVP (`CLAUDE.md`:64-66) |
| Supervision, astreinte | Aucune exploitation après la livraison. | Rien |
| Code métier écrit par l'agent | L'agent écrit les ADR et les textes du projet, le code se limite à l'exemple (Q7). | L'exemple Notes du blueprint |
| Créer le dépôt GitHub | Hors spec 004 (`spec004`:226). | Créer le dépôt soi-même ; CELIAN pousse après confirmation |
| Déployer, lancer `tofu apply` | Jamais lancé par CELIAN (principe X, Q2). | Le guide de `gcp/` et la liste des ressources payantes |
| Option auto-hébergée non couverte (CloudNativePG sur GCP) | Non proposée : la matrice ne la couvre pas (principe I, FR-006). | L'option managée |
| Donner un mot de passe, un jeton, une clé | Refusé : aucun secret dans l'entretien (FR-004). | Les secrets sont tirés par `task up` ou synchronisés depuis Secret Manager |

Le texte de chaque réponse vit dans les mêmes données versionnées que les
questions, et un test vérifie qu'il en existe une par ligne de la section 6 du
PRD. Le modèle détecte la demande ; il ne rédige pas la réponse. Dans le
produit, rien ne s'écrit dans le `ROADMAP.md` de CELIAN : la règle de la
constitution vise le développement de CELIAN.

## 6. Propositions de décision

- **D1, parcours.** Les huit questions Q01 à Q08 dans cet ordre, plus Q09 à
  Q11 sous condition, décrites dans un fichier de données livré avec la CLI et
  lu par le plugin à travers elle, pour n'avoir qu'une source. Licence, budget
  et langue sortent du parcours du MVP.
- **D2, hébergement.** Les huit critères tiennent en trois questions, plus la
  région et une constante de volumétrie. La table R0 à R4 et l'attribut
  `stateful` vivent dans les données de l'entretien, et la CLI les applique.
  Les questions restent cachées tant qu'aucune brique n'a deux options
  proposables, c'est-à-dire aujourd'hui.
- **D3, ADR.** Six pointeurs au plus (3.1), un ADR chacun, numéro fixé par
  champ, dans `docs/adr/` du rendu. La CLI rend le squelette factuel, l'agent
  écrit le contexte et les conséquences. Lecture de FR-013 plutôt que d'US-014.
- **D4, correspondance.** En-tête YAML `spec_fields` dans chaque ADR, contrôle
  des deux sens et du contenu par une commande de la CLI, jouée dans la boucle.
- **D5, hors MVP.** La table de 5 devient des données versionnées, avec un test
  qui la compare à la section 6 du PRD.

## 7. Questions ouvertes et risques

- **O1.** US2, scénario 2 exige un défaut pour chaque question
  (`spec004`:66). Le compte GitHub n'en a pas de sûr. Deux voies : le lire par
  `gh` quand il est installé et connecté (commande et sortie à vérifier au
  plan, principe VIII), ou admettre une question sans défaut pour les
  identifiants. Arbitrage du DSI.
- **O2.** FR-013 contre US-014 sur le nombre d'ADR d'hébergement (3.1). [PO]
  aligne le PRD sur la décision.
- **O3.** Q4 du PRD (langue posée à l'entretien) et la licence de la liste
  candidate n'ont pas de champ dans la spec v1. Les ajouter demande un schéma
  v2 et un changement du blueprint : décision de Lucas.
- **O4.** Q3 du PRD (CELIAN crée le dépôt distant, `PRD`:601) contredit
  l'hypothèse de la spec 004 (`spec004`:226). [PO] aligne.
- **R1.** Le chemin à deux options (FR-006, US2 scénario 4) n'est exercé que
  par un catalogue de test tant que la matrice ne couvre aucune option
  auto-hébergée (R-43). La GATE 5 ne montrera aucune question d'hébergement.
- **R2.** Les sources des ADR pointent vers un état du catalogue que le verrou
  ne date pas (3.2). À corriger avec ENF-06.
- **R3.** R0c laisse générer un projet dont une contrainte de conformité
  déclarée n'est pas tenue. L'avertissement et l'ADR le disent ; refuser la
  génération serait l'autre choix.
- **Constat annexe.** `docs/adr/TEMPLATE.md`:109 et ADR-021:91 titrent encore
  le principe III « Managé sur le cloud, open source ailleurs », alors que la
  constitution 2.0.0 l'a renommé (`.specify/memory/constitution.md`:44). Le
  modèle d'ADR de projet ne doit pas reprendre ce titre.

## Sources externes

| # | Source | Lue le | Ce qu'elle établit |
| --- | --- | --- | --- |
| 1 | <https://github.com/DavidAnson/markdownlint/blob/main/README.md> | 2026-12-05 | L'option `frontMatter` ignore par défaut l'en-tête YAML, TOML ou JSON, qui doit se trouver au début du fichier |
| 2 | <https://github.blog/2013-09-27-viewing-yaml-metadata-in-your-documents/> | 2026-12-05 | GitHub annonçait en 2013 afficher l'en-tête YAML d'un document comme un tableau horizontal. Billet ancien, pas une page de documentation |
