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

Non mesuré. La tâche demande un temps relevé sur une entrée relue pour de bon, chronométré. Aucune relecture complète d'une entrée n'a été chronométrée dans cette étape : les agents de l'étape 5a ont écrit des entrées neuves, et un temps d'écriture n'est pas un temps de relecture. Écrire un chiffre à partir de ces durées serait inventer une mesure (principe VIII).

À faire : [ARCHI] chronomètre la première relecture réelle, celle de `kubernetes-cluster` ou de `gateway` en mai 2027, et complète ce fichier. D'ici là, le coût d'une relecture se borne par le nombre de sources : une entrée porte de 5 à 14 sources (`grep -c read_on` sur les fichiers donne 76 : les 8 `read_on` des condensats, 4 dans `kubernetes-cluster` et 4 dans `secret-scanner`, ne figurent pas dans la sortie de `--list-expiry`).

## Conclusion pour la condition de révision de l'ADR-009

Condition : « la charge de relecture mesurée en phase 3 dépasse ce que l'équipe tient ».

Provisoire, faute du temps mesuré. Le volume ne la déclenche pas : 68 sources et 21 unités pour neuf briques, deux relectures par an. Deux points demandent une décision plutôt qu'un constat :

1. Les échéances se concentrent en deux fenêtres de deux semaines. Un lot de 34 lectures le même jour se tient mal. Proposition : étaler les relectures en relisant chaque entrée à son propre rythme dès la première échéance, ce qui désynchronise les dates sans changer la règle.
2. Le catalogue va grandir avec le blueprint (observabilité, API, front). Le chiffre se remesure à la fermeture de l'étape 19, par la même commande, avec le temps cette fois.

La condition reste donc ouverte. Elle se tranche quand le temps d'une relecture réelle est connu.
