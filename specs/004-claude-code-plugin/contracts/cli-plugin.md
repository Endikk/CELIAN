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

Lance, dans l'ordre : `pre-commit run --all-files`, `task check`, `task test`,
`task up` (profil du rendu), `celian adr-check`. Compare l'arbre au
`base-tree` avant de commencer.

| Code | Sens |
| --- | --- |
| 0 | toutes les vérifications passent |
| 1 | seul un fichier de l'agent (ADR) échoue ; l'agent peut corriger |
| 2 | environnement : outil absent, mémoire du moteur insuffisante |
| 3 | une personne doit agir : défaut du blueprint, limite de trois corrections atteinte, fichier hors zone modifié |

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
