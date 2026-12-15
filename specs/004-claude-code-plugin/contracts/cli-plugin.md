# Contrat : commandes de la CLI pour le plugin

Spec : FR-002 à FR-018. Décisions : [research.md](../research.md), RS-03 à
RS-08. Les codes 1 et 2 gardent le sens de D9 ; le code 3 garde le sens qu'il a
pour `update`.

## `celian doctor`

Contrôle chaque outil de `plugin/data/prerequisites.yaml`, sur le `PATH` que
`check` utilise : dossiers absolus qui existent (`toolrun.clean_path`, RS-07
point 2f). Une entrée vide, `.` ou relative ne compte pas (S37-6).

| Code | Sens |
| --- | --- |
| 0 | tout est présent |
| 2 | un outil manque ; une ligne `missing: <outil>: <lien officiel>` par outil ; pour un outil que pose `tests/tools/install.sh`, la ligne ne porte pas de lien, et une dernière ligne `install: bash <script> <dossier> <outils>` donne la seule commande à proposer : le script du golden repo du clone, qui fige chaque version et vérifie chaque SHA-256, vers `CELIAN_TOOLS_DIR`, que le lanceur met en tête du `PATH` de la CLI (E43-1). Sans dossier valide (absolu, sans caractère d'une catégorie qui commence par C, ni U+2028 ni U+2029, S59-3 ; les lettres hors ASCII passent), ou quand le chemin du script porte un tel caractère, aucune ligne `install:` et chaque outil garde son lien (S43-2, S43-4) ; le lanceur refuse les mêmes caractères dans `CLAUDE_PLUGIN_DATA`, Cf excepté (E44-4) |

## `celian answers <réponses> --out <spec>`

Traduit le fichier de réponses en spec v1, puis la valide. La spec ne remplace
le fichier précédent qu'une fois valide.

Options ajoutées à l'étape 31 (E31-2) :

- `--set ID=VALUE`, répétable : écrit une réponse dans le fichier de réponses,
  retire les réponses rendues caduques et fait suivre les défauts dérivés
  (FR-007). Une liste prend des valeurs séparées par des virgules ;
- `--pending` : affiche en JSON un objet : `delimiter`, le délimiteur du
  prochain `--set-file` ou `--set-stdin` (S37-9) ; `answer_file`, le chemin
  absolu du fichier de la prochaine réponse libre (S40-1) ; `answered`, chaque réponse
  du fichier avec `id`, `text` et `value`, dans l'ordre des questions (S37-7) ;
  `questions`, les questions affichées et sans réponse, dans l'ordre, avec
  leur valeur par défaut (FR-017), et pour un texte ou une liste leur
  règle `rule` en mots (E43-4). Exclusive de `--out`. Un `--pending` qui
  n'écrit aucune réponse, sur un fichier qui en porte déjà, imprime
  `resumed: <fichier>: N answer(s) ...` sur la sortie d'erreur : le skill
  montre `answered` au tech lead avant toute question, le fichier pouvant
  venir d'un dépôt cloné. La CLI ne distingue pas une session d'un fichier
  cloné, donc la ligne revient à chaque `--pending` sans réponse : le skill
  ne la lit qu'au premier appel de la session (E43-5) ;
- `--github-account` : le compte que le skill lit par
  `gh api user --jq .login`. La CLI ne lance pas `gh` (verdict [SECU] du
  2026-12-05, E31-1) ; sans compte, dépôt et propriétaires n'ont pas de
  défaut. La valeur entière doit avoir la forme d'un identifiant GitHub :
  lettres ASCII, chiffres et tirets, 39 caractères au plus, ni tiret en bord
  ni deux tirets de suite (S37-10, RS-15 de la spec 002) ;
- `--questions` : un autre fichier de questions que `plugin/data/questions.yaml`.

Option ajoutée après la relecture [SECU] du 2026-12-07 (S37-1) :

- `--set-stdin ID` : écrit la réponse à `ID` lue sur l'entrée standard,
  4096 octets au plus, en UTF-8. Une seule fois par appel, appliquée après
  les `--set` ; refusée avec un `--set` sur la même question. Le skill y passe
  toute réponse de texte ou de liste, par un here-document au délimiteur cité :
  aucune réponse libre n'entre dans la ligne de commande. `--set` ne garde que
  les choix, dont la valeur est fermée ; une valeur hors de la liste est
  refusée avant toute écriture et toute sortie.

Option ajoutée après le complément [SECU] du 2026-12-07 (S37-9) :

- `--delimiter D` : le mot du here-document qui porte l'entrée standard,
  exigé avec `--set-stdin` et refusé sans lui (puis, depuis S39-2, le nom du
  fichier de `--set-file`). Chaque `--pending` tire
  `CELIAN_ANSWER_` suivi de 32 chiffres hexadécimaux (`secrets.token_hex(16)`)
  et le garde dans le fichier de réponses ; `--set-stdin` n'accepte que le
  dernier tiré, une seule fois. Un refus de la réponse le laisse valable. Une
  réponse qui contient le délimiteur est refusée, et le consomme : le fichier
  de réponses ne le garde plus, et le message demande un nouveau `--pending`
  (S39-3). Personne ne connaît le mot avant que la CLI le tire : une réponse
  collée ne peut pas fermer le here-document avant sa fin, et un agent qui
  oublie la règle reçoit un refus.

Option ajoutée après la relecture [SECU] du lot 2 (S39-2, décision du DSI du
2026-12-07) :

- `--set-file ID` : écrit la réponse à `ID` lue dans son fichier, puis
  retire le fichier. Mêmes règles que `--set-stdin` (une réponse libre par
  appel, après les `--set`, `--delimiter` exigé), sauf qu'un fichier vide est
  la réponse vide. Le skill y passe désormais toute réponse de texte ou de
  liste : l'agent l'écrit avec l'outil Write au chemin `answer_file` du
  dernier `--pending`, et la ligne de commande ne porte que l'`id` et le
  délimiteur.

Changement après la relecture [SECU] du lot 3 (S40-1, S40-2 et S40-4,
décision du DSI du 2026-12-07) : le fichier quitte
`${CLAUDE_PLUGIN_DATA}/answers/`, sous `~/.claude/`, chemin protégé de Claude
Code.

- Le fichier vit dans `.celian-answer-files/<délimiteur>`, à côté du fichier
  de réponses. `--set-file ID` ne prend plus de chemin : un `ID` qui porte `=`
  ou `/` est refusé, et la CLI reconstruit le chemin depuis le fichier de
  réponses et le délimiteur donné.
- `--pending` crée ce dossier en 0700, ou le referme en 0700 ; il refuse un
  lien, un objet qui n'est pas un dossier ou un dossier d'un autre compte
  (code 2, rien d'écrit ni d'imprimé). Il y écrit un `.gitignore` qui porte
  `*` quand il en manque un, par le descripteur du dossier, en
  `O_CREAT|O_EXCL|O_NOFOLLOW` : un nom déjà pris, lien compris, reste tel quel
  (S41-4, S47-8). Il retire ensuite, par le descripteur
  du dossier et sans suivre de lien, chaque entrée dont le nom entier a la
  forme d'un délimiteur, un dossier excepté.
- `--set-file` ouvre le dossier en `O_DIRECTORY|O_NOFOLLOW`, vérifie par
  `fstat` qu'il appartient à l'utilisateur et qu'il est en 0700, sans le
  réparer ; puis il ouvre le fichier par ce descripteur (`dir_fd`) en
  `O_NOFOLLOW|O_NONBLOCK`, vérifie par `fstat` un fichier régulier de
  l'utilisateur de 4096 octets au plus, le lit et le retire par le même
  descripteur.
- Un refus de `--set-file` qui tombe avant la lecture du fichier porte
  `--set-file: the file of the answer is left unread` ; le fichier reste, et
  le `--pending` suivant le retire. Un refus après la lecture ne le porte pas,
  et le fichier est déjà retiré.
- `--set-stdin` reste pour une personne au terminal ; le skill ne l'emploie
  plus, ni aucun here-document.

Règles ajoutées par la même relecture (S40-5, S40-6) : `--set` ne prend
qu'une question de type `choice` ; sur un texte ou une liste, il rend le code
2, `--set takes a choice only`. Le champ `updated_at` d'un fichier de réponses
trouvé manque, ou a la forme qu'écrit la CLI,
`datetime.now(UTC).isoformat(timespec="seconds")` en texte ; sinon le fichier
est refusé, code 2, sans que la valeur soit imprimée.

Règle ajoutée après la même relecture (S39-1) : chaque réponse, tapée ou
trouvée dans le fichier de réponses, est tenue à la forme du champ de la spec
qu'elle remplit dans `schema/spec.schema.json` (motif, `maxLength`,
`maxItems`), et ne porte aucun caractère d'une catégorie Unicode qui commence
par C (Cc et Cf, puis Cs, Co et Cn depuis S40-3), ni U+2028 ou U+2029. Un
fichier de réponses refusé rend le code 2 sans imprimer
aucune de ses valeurs ni de ses clés. Une valeur par défaut qui ne tient plus
son champ, après le changement d'une autre réponse, est retirée.

Une entrée standard sans aucun octet est refusée (S37-11) : la réponse vide
s'écrit par une ligne vide. Le fichier de réponses et la spec s'écrivent dans
un fichier temporaire tiré par `mkstemp` dans leur dossier, puis renommé par
`os.replace` ; un fichier de réponses ou une cible de `--out` qui est un lien,
mort compris, est refusé (S37-4). Une réponse trouvée dans le fichier suit les
règles d'une réponse tapée, une seule ligne comprise (S37-7).

Une réponse tient sur une ligne, par l'une ou l'autre option : un saut de
ligne dans la valeur, blancs de bord retirés, rend le code 2. Aucun champ de
la spec que remplit une question n'en accepte (`line200` et les motifs de
`schema/spec.schema.json`) : le refus arrive avec la question, et non à
`--out` après tout l'entretien.

| Code | Sens |
| --- | --- |
| 0 | spec écrite et valide, ou réponse écrite, ou questions affichées |
| 1 | réponses qui donnent une spec refusée ; erreurs de `validate` ; une ligne `missing: <id>` par réponse manquante |
| 2 | fichier illisible ou hors de sa forme, `updated_at` compris (S40-5), question inconnue ou non affichée, `--set` sur un texte ou une liste (S40-6), choix hors liste, réponse hors de la forme de son champ ou qui porte un caractère interdit (S39-1, S40-3), réponse sur plusieurs lignes, entrée standard vide, trop longue ou hors UTF-8, dossier des réponses libres ou fichier de `--set-file` refusé, chemin donné à `--set-file` (S39-2, S40-1, S40-2), deux réponses libres dans un appel, réponse libre doublée d'un `--set` sur la même question, `--delimiter` absent, faux, déjà servi ou sans réponse libre, réponse qui contient le délimiteur (qui est alors consommé, S39-3), compte GitHub hors de la règle, fichier de réponses ou cible de `--out` qui est un lien, environnement |

## `celian check <dossier> [--json]`

Contrôle `.git/config`, `.git/hooks/`, `.git/info/attributes` et
`.git/commondir` (S37-2), puis compare l'arbre au `base-tree` avant de
commencer ; `.DS_Store` et `Thumbs.db` ne
comptent pas (E33-17). Lance ensuite `celian adr-check`, dans le même
processus (E33-16, E33-19) ; son échec saute les vérifications du blueprint. Puis les entrées de la table fermée (RS-07,
verdict [SECU]), dans l'ordre :
`pre-commit run --show-diff-on-failure --files` sur les ADR de l'agent s'il y
en a (E33-7), `pre-commit run --all-files --show-diff-on-failure`,
`task -x check`, `task -x test`, `task -x up` si le rendu a `local/` (profil
du rendu). Un échec du blueprint arrête les suivantes. Rapport `--json` :
`data-model.md`. `celian update` réécrit `base-tree` et remet le compteur à
zéro sur son code 0 (E33-18).

Décision du DSI sur S43-1 et S43-3 (étape 44). Une ligne `wrong tool:` du
journal ne sert qu'à classer l'échec (code 2, raison `wrong_tool`) et à
nommer l'outil, puisque la sortie du projet peut l'écrire. Elle ne classe
que si elle nomme un outil de `plugin/data/prerequisites.yaml`. Chaque
vérification porte deux champs : `wrong_tools`, les noms de ces outils, et
`install`, la commande que la CLI construit seule à partir des outils
`pinned` de la liste et du script `tests/tools/install.sh` du projet, ou
`null` quand il n'y a rien à installer. Aucun texte du journal n'entre dans
`install`. `output_tail` reprend la fin de sortie habituelle, sans les lignes
`wrong tool:`. Le skill `check` ne propose que le champ `install`, jamais une
commande lue dans `output_tail`. Sans `--json`, la sortie d'erreur ajoute
`<vérification>: wrong tools: <outils>` et `<vérification>: install:
<commande>`, et chaque ligne de `output_tail` sous la forme
`<vérification>: | <ligne>`, découpée sur le seul saut de ligne (S44-1).

| Code | Sens |
| --- | --- |
| 0 | toutes les vérifications passent |
| 1 | seul un fichier de l'agent (ADR) échoue ; l'agent peut corriger |
| 2 | environnement : outil absent ou trouvé dans le projet, outil du poste absent ou d'une autre version que celle que le projet fige (ligne `wrong tool:` d'un contrôle, raison `wrong_tool`, E43-2), refus du préalable de `task up` (moteur, mémoire, ports), délai dépassé, autre `check` en cours, dossier qui n'est pas un rendu |
| 3 | une personne doit agir : défaut du blueprint (`blueprint`), limite de trois corrections atteinte (`limit`), fichier hors zone modifié ou `.git/` modifié (`outside_zone`) |

## `celian adr-write <dossier>`

Ajoutée à l'étape 32 (E32-2). Écrit dans `docs/adr/` du projet la partie
factuelle de chaque ADR que la spec demande : `ADR-001-targets.md` toujours,
`ADR-002-local-profile.md` avec `local`, `ADR-003` à `ADR-006`
(`<brique>-hosting.md`) avec `gcp`. Soit 2, 5 ou 6 fichiers. Chaque ADR ouvre
sur un en-tête YAML `spec_fields:`, la liste des champs qu'il couvre.

La commande lit `celian.spec.yaml`, vérifiée comme par `validate`,
`celian.lock.yaml`, dont l'empreinte du catalogue doit être celle du catalogue
lu (E32-3), et les questions (`--questions`, défaut
`plugin/data/questions.yaml`). Le contexte et les conséquences reviennent à
l'agent, entre deux lignes marquées par section :

```markdown
<!-- celian:agent context -->
texte de l'agent
<!-- celian:agent end -->
```

La section `consequences` suit la même forme. Relancée, la commande garde le
texte entre les marques et réécrit le reste. Elle n'écrit jamais à travers un
lien.

| Code | Sens |
| --- | --- |
| 0 | ADR écrits ; une ligne `wrote: docs/adr/<fichier>` par fichier |
| 1 | spec refusée ; un ADR existant qui n'est pas un fichier ordinaire, ou dont les marques sont cassées ; rien n'est écrit |
| 2 | environnement : dossier, spec ou verrou absent, verrou sans empreinte ou avec une autre, catalogue ou questions illisibles |

## `celian adr-check <dossier>`

Vérifie que chaque champ concerné de la spec a son ADR, que chaque ADR nomme un
champ, que la raison de l'entretien est reprise mot pour mot, et que les faits
du catalogue sont identiques. Tout ce qui se trouve hors des lignes marquées
doit égaler, octet pour octet, le rendu de `adr-write` ; chaque section de
l'agent doit être écrite (E32-4). N'écrit rien.

| Code | Sens |
| --- | --- |
| 0 | correspondance complète |
| 1 | un écart ; une ligne `error: <fichier>: <champ>: [<règle>] <raison>` par écart |
| 2 | environnement, comme pour `adr-write` (ajouté à l'étape 32, E32-5) |

Règles : `adr-missing` (champ sans ADR), `adr-duplicate` (champ nommé par deux
ADR), `adr-field` (ADR qui nomme un champ que la spec n'a pas ou qui ne demande
pas d'ADR), `adr-name` (ADR renommé), `adr-header`, `adr-file`, `adr-markers`,
`adr-layout` (texte hors des marques), `adr-reason` (raison réécrite),
`adr-decision`, `adr-facts` (fait du catalogue changé), `adr-text` (section de
l'agent vide).

## `celian commit <dossier>`

Fait le premier commit si `last-check.json` rend `pass` pour l'arbre courant,
avec les hooks du projet, sans `--no-verify`. Précisions de l'étape 34 (E34-1
à E34-5) : mêmes contrôles préalables que `check` (`.git/`, verrou, zone, un
fichier ignoré neuf compris), puis les entrées `hooks-install` et `commit` de
la table fermée, avec un nouveau contrôle de `.git/hooks/` entre les deux.
Seule l'entrée `commit` reçoit `SSH_AUTH_SOCK` et `GPG_AGENT_INFO`.

| Code | Sens |
| --- | --- |
| 0 | commit fait ; une ligne `committed: <sha> <message>` |
| 2 | environnement : dossier qui n'est pas un rendu, autre `check` ou `commit` en cours, `core.hooksPath` du poste, outil absent ou trouvé dans le projet, échec ou délai dépassé de `hooks-install` ou de `commit` (ajouté à l'étape 34, E34-3) |
| 3 | pas de `pass` pour l'arbre courant, dépôt qui a déjà un commit, `.git/` ou zone modifiés ; une ligne `refused: <raison>` par refus |

## Ce que la CLI ne fait pas

Elle ne crée pas de dépôt distant, ne pousse pas et ne lance aucune commande
cloud. La création du dépôt GitHub et le push passent par le skill de
livraison, après la confirmation du tech lead (question Q3 du PRD).
