# Durée de la validation et de la génération (T104)

Mesure du 2026-12-03, rapportée au budget de 15 minutes de la spec 001 (SC-009 de cette spec, ENF-01, R-04). Partie locale faite par [DEV] sur le poste de Lucas ; partie « dans la CI » relevée par le DSI sur trois runs de la PR #130.

## Ce qui a été mesuré

Une génération complète du blueprint SaaS B2B : la spec `schema/examples/valid/golden.yaml` (cibles `local` et `gcp`, profil `standard`), rendue par la CLI de CELIAN dans un dossier neuf, puis copiée dans `golden/saas-b2b/`. Le rendu compte 771 fichiers suivis une fois copié.

La commande est `pre-commit run golden-render --hook-stage manual`, qui lance `scripts/golden/render.sh`. Elle est la seule voie par laquelle Python tourne dans cette session : la durée inclut donc le démarrage de pre-commit et de son environnement (déjà installé), le contrôle que le blueprint égale `HEAD`, et la copie finale. Elle ne mesure pas un `celian generate` lancé seul.

La CLI imprime elle-même la durée de ses étapes. Relevé du dernier passage, avec `-v` :

| Étape | Durée |
| --- | --- |
| `guards` (gardes de Copier sur `copier.yml`) | 2,046 s |
| `validate` (`celian validate` : schéma, catalogue, résolution) | 0,088 s |
| `render` (Copier, tout le blueprint) | 9,775 s |
| `copy-spec`, `write-lock`, `git-init` | 0,019 s au total |

Premier passage, relevé avec les mêmes étapes : `guards` 1,676 s, `validate` 0,084 s, `render` 8,354 s.

## Durée de bout en bout, sur ce poste

Sept exécutions de `pre-commit run golden-render --hook-stage manual`, mesurées par `time` (durée écoulée) : 10,657 s, 10,059 s, 9,816 s, 9,928 s, 11,918 s, 12,306 s et 12,585 s. Minimum 9,8 s, maximum 12,6 s, médiane 10,7 s.

Poste : Mac Apple M4 Pro, 14 cœurs, 24 Gio de mémoire, macOS 27.2.1, arm64. D'autres agents tournaient en parallèle (charge moyenne de 3 à 4 relevée par `uptime` pendant la session) : les valeurs hautes viennent probablement de là, sans qu'une mesure à vide l'ait confirmé.

## Ce que la mesure ne couvre pas

- `celian validate` seul, en processus à part : l'étape `validate` ci-dessus ne compte pas le démarrage de l'interpréteur. Le hook `run the spec examples through celian validate` tourne sur chaque exemple de spec, sans que sa durée ait été relevée ici.
- Un rendu à une seule cible ou en profil `lite` : plus petit, non mesuré.
- Le temps d'un utilisateur : l'entretien guidé, l'agent qui écrit les ADR et les textes du projet, et le démarrage du projet sur son poste (`task up`, de 54 s à 940 s selon le profil et le cache, relevés du 2026-12-01 dans `specs/001-golden-repo-saas-b2b/demo-report.md`) ne sont pas dans ce fichier.
- Un poste sans environnement pre-commit déjà installé : la création de l'environnement (Copier et ses dépendances) demande le réseau et n'a pas été mesurée.

## Dans la CI

Relevé le 2026-12-03 par le DSI, sur les trois derniers runs du workflow `ci.yml` de la PR #130, par l'API des jobs de GitHub Actions (début et fin de chaque étape, à la seconde près). Le job `golden-render` rend dans un dossier neuf (`scripts/golden/compare.sh`).

| Mesure | Valeur |
| --- | --- |
| Runs lus | 47108350475 (`761bc77`, 12:43 UTC), 47113491797 (`6b186b3`, 13:13 UTC), 47134077571 (`7f029fd`, 15:04 UTC) |
| Rendu de `golden.yaml` et comparaison, job `golden-render` | 7 s, 8 s, 8 s ; moyenne 7,7 s |
| Étape `validate` | pas d'étape à part : `celian generate` valide la spec avant de rendre, sa durée est comprise dans la ligne suivante |
| Étape `celian generate` du job `blueprint-matrix`, cinq combinaisons sur trois runs | de 3 à 6 s ; `both-standard`, la spec du golden : 5 s, 5 s, 4 s, moyenne 4,7 s |
| Durée d'un job `blueprint-matrix` | de 185 à 431 s, dont 171 à 407 s pour `tests/run-static.sh` du rendu ; le rendu en fait au plus 3 % |

Sur le runner, le rendu prend environ deux fois moins de temps que sur le poste (4,7 s en moyenne pour `both-standard`, contre une médiane de 10,7 s). L'ordre de grandeur est confirmé : très loin des 60 secondes de SC-009.

## Rapport au budget de 15 minutes

Le budget est de 900 s pour toute la promesse du produit. La génération mesurée ici prend de 10 à 13 s : environ 1,3 % du budget. La cible de départ de SC-009, moins de 60 secondes, tient avec une marge d'un facteur cinq sur ce poste. Ce que consomme le budget est ailleurs : le premier `task up` du projet généré, en standard, a pris de 813 s à 940 s à froid (2026-12-01).

## Correction proposée de SC-009 et de H13

À arbitrer par le DSI, rien n'est modifié dans la spec :

- H13 dit que le seuil de 60 secondes est une hypothèse. Elle se confirme sur ce poste : une génération complète prend de 10 à 13 s, contre 0,48 s pour le gabarit de quatre fichiers de l'ADR-002. Les gardes de Copier en coûtent à elles seules 2 s.
- SC-009 peut garder 60 secondes comme cible et citer cette mesure : la partie « dans la CI » confirme l'ordre de grandeur (de 3 à 6 s sur le runner).
- La mesure du démarrage à froid du projet généré, qui est celle qui décide du budget de 15 minutes, relève de T041 et du rapport de démo de la spec 001, pas de ce fichier.
