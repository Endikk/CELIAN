# Durées de la matrice (SC-007, T034)

Relevé du 2026-12-04 par le DSI, sur les trois premiers runs verts du workflow
`.github/workflows/blueprint-matrix.yml`. Source : `gh api
repos/Endikk/CELIAN/actions/runs/<id>/jobs`, durée d'un job égale à
`completed_at` moins `started_at`, en secondes.

| Run | Événement | Commit | Durée totale du run |
| --- | --- | --- | --- |
| 47223037686 | `pull_request` de #133 | `ad1993e` | 786 s |
| 47226088731 | `pull_request` de #133 | `69a4314` | 540 s |
| 47229963522 | `push` sur `main` | `c92f65d` | 647 s |

## Par partie

| Partie | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| `changes` | 7 | 5 | 6 |
| `matrix-static (local-lite)` | 270 | 266 | 352 |
| `matrix-static (local-standard)` | 316 | 378 | 316 |
| `matrix-static (both-lite)` | 497 | 489 | 351 |
| `matrix-static (both-standard)` | 547 | 437 | 421 |
| `matrix-static (gcp-only)` | 266 | 213 | 227 |
| `matrix-boot (local-lite)` | 130 | 139 | 132 |
| `matrix-boot (local-standard)` | 196 | 233 | 172 |
| `matrix-boot (both-lite)` | 137 | 132 | 145 |
| `matrix-update` | 481 | 519 | 432 |
| `blueprint-matrix` (verdict) | 11 | 5 | 6 |

## Lecture

- Les parties tournent en parallèle : la durée d'un run suit la partie la plus
  longue, une partie statique avec deux cibles ou l'épreuve de mise à jour.
- Le démarrage court est plus rapide que l'estimation de RS-01 (150 à 165 s en
  `lite`, 240 à 260 s en `standard`) : 130 à 145 s en `lite`, 172 à 233 s en
  `standard`.
- Les parties statiques coûtent le plus : rendu par la CLI, puis
  `tests/run-static.sh` et les tests de la combinaison.
- Échecs réseau : aucun sur ces trois runs. Le premier run de #133
  (47223037290, workflows `ci`) a échoué sur un test, pas sur le réseau (E23-1).

## Cible proposée

Un run de `blueprint-matrix` sous 15 minutes. Les trois relevés vont de 9 à
13 minutes ; la cible laisse la marge d'un runner lent sans couvrir une
régression. À revoir si une partie dépasse 10 minutes seule. Proposition du
DSI, validée par Lucas à la GATE 4, le 2026-12-05 : 15 minutes au plus.
