# Charge de relecture du catalogue complet (T041)

Mesuré le 2026-12-01, sur la branche `feat/p3-s5a`, par [DEV] à la demande du DSI. Source des chiffres : la sortie de `python scripts/catalog/check_catalog.py --list-expiry`, lancée par `pre-commit` (T040), au jour 2026-12-01. Le contrôle de fraîcheur lui-même est celui de l'[ADR-009](../../docs/adr/ADR-009-catalogue.md) : six mois pour `verified_on` et pour chaque `read_on`, douze mois pour `last_release_on`.

## Ce qui a été compté

| Mesure | Valeur au 2026-12-01 |
| --- | --- |
| Entrées (un fichier par brique) | 9 : `cache`, `database`, `gateway`, `gitops`, `identity`, `kubernetes-cluster`, `secret-scanner`, `secrets`, `test-mail` |
| Unités vérifiées (une cible, une option `gcp` ou un composant) | 21, donc 21 dates `verified_on` |
| Sources à relire (`read_on`) | 68 |
| Contrôles d'ancienneté de release (`last_release_on`) | 13 |
| Lignes de la sortie `--list-expiry` | 102 (68 + 21 + 13) |
| Première échéance | 2027-05-19, `kubernetes-cluster`, cible `local` (5 sources et sa vérification, lues le 2026-11-19) |
| Première échéance d'ancienneté de release | 2027-08-26, `kubernetes-cluster`, cible `local` |

Les 68 sources tombent toutes dans une fenêtre de quatorze jours :

| Échéance | Sources |
| --- | --- |
| 2027-05-19 | 5 |
| 2027-05-20 | 24 |
| 2027-05-25 | 5 |
| 2027-06-01 | 34 |

## Relectures sur douze mois

La règle des six mois donne deux relectures complètes par an. Sur douze mois, à catalogue constant : 136 lectures de source, 42 mises à jour de `verified_on`, plus la surveillance des 13 dates de release, qui ne demande une relecture que si une release dépasse douze mois. Moyenne : un peu plus de 11 lectures de source par mois.

La moyenne cache la forme réelle. Les 68 lectures tombent en deux vagues de deux semaines, fin mai et fin novembre, parce que les entrées ont été écrites en trois jours (les 2026-11-19, 2026-11-20 et 2026-12-01). Une vague de 34 lectures le 2027-06-01 est la plus lourde.

## Temps d'une relecture

Mesuré le 2026-12-03, sur la branche `docs/catalog-close`. Un agent [ARCHI] a relu pour de bon l'entrée `gateway`, et n'a rien fait d'autre dans sa tâche : 7 sources, 2 unités (`local` et `gcp`). Il a rouvert chaque source officielle, confirmé chaque fait, puis mis à jour les 7 `read_on` et les 2 `verified_on`. Les faits sont restés les mêmes ; une description du comité de pilotage a été précisée.

| Mesure | Valeur |
| --- | --- |
| Durée de la tâche, lue sur la notification de fin de l'agent | 92,4 s |
| Appels d'outils | 21, dont 16 lectures web (7 sources, 9 pour finir des pages tronquées ou contrôler par l'API) |
| Sources relues, confirmées, corrigées, injoignables | 7, 7, 0, 0 |
| Temps par source | 13,2 s en moyenne |

Ce que la mesure ne dit pas :

- C'est un temps d'agent, et non d'une personne. La part humaine est la relecture du diff par Lucas avant la fusion, et elle n'est pas mesurée.
- `gateway` est une entrée sans changement de fait. Une source qui a changé demande une correction, un écart et parfois un ADR : ce cas n'est pas mesuré.
- Une seule entrée. `kubernetes-cluster` porte 18 `read_on` dans son fichier.

Extrapolation linéaire, à titre d'ordre de grandeur et non de mesure : 68 sources font environ 15 minutes d'agent par vague complète, et la vague la plus lourde, 34 sources le 2027-06-01, environ 7 minutes et demie.

## Conclusion pour la condition de révision de l'ADR-009

Condition : « la charge de relecture mesurée en phase 3 dépasse ce que l'équipe tient ».

Constat du DSI, le 2026-12-03, confirmé par Lucas à la GATE 4 le 2026-12-05 : la condition n'est pas déclenchée. Le volume (68 sources, deux vagues par an) et le temps mesuré d'une relecture d'agent restent faibles. Ce qui reste coûteux, c'est la relecture humaine des diffs et le cas d'une source qui change. Les deux points ouverts restent :

1. Les échéances se concentrent en deux fenêtres de deux semaines. Proposition maintenue : relire chaque entrée à son propre rythme dès la première échéance, ce qui désynchronise les dates sans changer la règle. La relecture de `gateway` du 2026-12-03 commence ce décalage.
2. Le catalogue va grandir avec le blueprint. Le chiffre se remesure avec la même commande quand une brique entre, et le temps se mesure de nouveau sur la première relecture d'une entrée dont une source a changé.
