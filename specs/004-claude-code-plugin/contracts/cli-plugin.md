# Contrat : commandes de la CLI pour le plugin

Spec : FR-002 à FR-018. Décisions : [research.md](../research.md), RS-03 à
RS-08. Les codes 1 et 2 gardent le sens de D9 ; le code 3 garde le sens qu'il a
pour `update`.

## `celian doctor`

Contrôle chaque outil de `plugin/data/prerequisites.yaml`.

| Code | Sens |
| --- | --- |
| 0 | tout est présent |
| 2 | un outil manque ; une ligne `missing: <outil>: <lien officiel>` par outil |

## `celian answers <réponses> --out <spec>`

Traduit le fichier de réponses en spec v1, puis la valide. La spec ne remplace
le fichier précédent qu'une fois valide.

Options ajoutées à l'étape 31 (E31-2) :

- `--set ID=VALUE`, répétable : écrit une réponse dans le fichier de réponses,
  retire les réponses rendues caduques et fait suivre les défauts dérivés
  (FR-007). Une liste prend des valeurs séparées par des virgules ;
- `--pending` : affiche en JSON les questions affichées et sans réponse, dans
  l'ordre, avec leur valeur par défaut (FR-017). Exclusive de `--out` ;
- `--github-account` : le compte que le skill lit par
  `gh api user --jq .login`. La CLI ne lance pas `gh` (verdict [SECU] du
  2026-12-05, E31-1) ; sans compte, dépôt et propriétaires n'ont pas de
  défaut ;
- `--questions` : un autre fichier de questions que `plugin/data/questions.yaml`.

| Code | Sens |
| --- | --- |
| 0 | spec écrite et valide, ou réponse écrite, ou questions affichées |
| 1 | réponses qui donnent une spec refusée ; erreurs de `validate` ; une ligne `missing: <id>` par réponse manquante |
| 2 | fichier illisible, question inconnue ou non affichée, choix hors liste, environnement |

## `celian check <dossier> [--json]`

Contrôle `.git/config`, `.git/hooks/` et `.git/info/attributes`, puis compare
l'arbre au `base-tree` avant de commencer ; `.DS_Store` et `Thumbs.db` ne
comptent pas (E33-17). Lance ensuite `celian adr-check` quand la commande
existe, sinon l'entrée est notée `absent` (E33-16) ; son échec saute les
vérifications du blueprint. Puis les entrées de la table fermée (RS-07,
verdict [SECU]), dans l'ordre :
`pre-commit run --show-diff-on-failure --files` sur les ADR de l'agent s'il y
en a (E33-7), `pre-commit run --all-files --show-diff-on-failure`,
`task -x check`, `task -x test`, `task -x up` si le rendu a `local/` (profil
du rendu). Un échec du blueprint arrête les suivantes. Rapport `--json` :
`data-model.md`. `celian update` réécrit `base-tree` et remet le compteur à
zéro sur son code 0 (E33-18).

| Code | Sens |
| --- | --- |
| 0 | toutes les vérifications passent |
| 1 | seul un fichier de l'agent (ADR) échoue ; l'agent peut corriger |
| 2 | environnement : outil absent ou trouvé dans le projet, refus du préalable de `task up` (moteur, mémoire, ports), délai dépassé, autre `check` en cours, dossier qui n'est pas un rendu |
| 3 | une personne doit agir : défaut du blueprint (`blueprint`), limite de trois corrections atteinte (`limit`), fichier hors zone modifié ou `.git/` modifié (`outside_zone`) |

## `celian adr-check <dossier>`

Vérifie que chaque champ concerné de la spec a son ADR, que chaque ADR nomme un
champ, que la raison de l'entretien est reprise mot pour mot, et que les faits
du catalogue sont identiques.

| Code | Sens |
| --- | --- |
| 0 | correspondance complète |
| 1 | un écart ; une ligne par écart |

## `celian commit <dossier>`

Fait le premier commit si `last-check.json` rend `pass` pour l'arbre courant,
avec les hooks du projet, sans `--no-verify`.

| Code | Sens |
| --- | --- |
| 0 | commit fait |
| 3 | pas de `pass` pour l'arbre courant |

## Ce que la CLI ne fait pas

Elle ne crée pas de dépôt distant, ne pousse pas et ne lance aucune commande
cloud. La création du dépôt GitHub et le push passent par le skill de
livraison, après la confirmation du tech lead (question Q3 du PRD).
