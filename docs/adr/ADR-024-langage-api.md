# ADR-024. L'API du blueprint SaaS B2B reste en ASP.NET Core 10

| Champ | Valeur |
| --- | --- |
| Statut | accepté |
| Date | 2026-12-05 |
| Auteur | DSI, sur le benchmark de [BENCH] |
| Décideur | Lucas, validation le 2026-12-05 (« Garder .NET ») |
| BENCH lié | [BENCH-018](../benchmarks/BENCH-018-langage-api.md) |
| Remplace | aucun ; le langage venait du brief, sans ADR |

## Contexte et problème

Le brief imposait un blueprint SaaS B2B en .NET et React, et le PRD range hors
MVP tout SaaS B2B dans une autre pile. Aucun benchmark ni ADR n'avait jugé le
langage de l'API. À la GATE 4, le 2026-12-05, Lucas a demandé de le comparer à
Python avant de décider de la montée vers .NET 11 (« Pourquoi pas le faire en
python ? regarde le mieux entre Python et DotNet ! »).

## Options considérées

| Option | Score BENCH (sur 100) | Verdict | Raison principale |
| --- | --- | --- | --- |
| A. ASP.NET Core 10 | 92 | retenue | licences permissives, maturité, expérience dev, image qui passe le scan bloquant du golden |
| C. Django | 84 | écartée | meilleure gouvernance, mais pas d'OpenAPI natif et l'essai le plus laborieux |
| B. FastAPI | 79 | écartée | toujours en 0.x, sans fondation, marque et deux tiers des commits chez son créateur |

L'empreinte sur PC ne départage pas : les trois prototypes démarrent en 1,6 s
et tiennent sous 75 Mio (BENCH-018, section 4). Hors grille, le débit d'un pod
.NET est environ dix fois celui d'un pod Python, et une bascule coûterait sept
étapes, dont environ 4 100 lignes de C# à remplacer (section 7).

## Décision

L'API du blueprint SaaS B2B reste en ASP.NET Core 10 (LTS). La montée vers
.NET 11 est une question distincte, non tranchée par cet ADR : la PR de
Renovate qui la propose reste non cochée, et Npgsql 11 attend avec elle.

## Conséquences

### Positives

- Aucun changement du blueprint, des contrôles ni des ADR existants.
- Le golden reste tel qu'il est validé depuis la phase 2.

### Négatives

- Le développement de .NET dépend d'un éditeur unique, malgré la .NET
  Foundation (écart au principe V, ci-dessous).
- L'image de construction (SDK) pèse 362,8 Mo compressés au premier
  `task up`, contre 63 Mo côté Python (BENCH-018, M9).

### Effet sur les cibles hors MVP

Aucun. Un blueprint data, après le MVP, relève d'un autre benchmark.

## Conformité à la constitution

| Principe | Effet | Justification |
| --- | --- | --- |
| I. Rien sans test automatique | respecté | Rien ne change ; les contrôles de l'API restent ceux du golden |
| II. Spec abstraite, catalogue concret | sans objet | Le langage de l'API n'est pas une brique de la spec |
| III. Hébergement choisi, open source ailleurs | sans objet | Aucun service hébergé en jeu |
| IV. Catalogue traçable | sans objet | Aucune entrée nouvelle au catalogue |
| V. Gouvernance ouverte d'abord | dérogation | Voir ci-dessous |
| VI. Récent mais éprouvé | respecté | .NET 10 est une LTS publiée, soutenue jusqu'au 2028-11-14 |
| VII. Une commande pour démarrer | respecté | Inchangé |
| VIII. Aucun fait de mémoire | respecté | Chaque fait est sourcé et daté dans BENCH-018 |
| IX. Aucun secret dans le dépôt | respecté | Inchangé |
| X. Aucune dépense cloud sans accord | respecté | Aucune action cloud |

### Dérogations

| Principe | Écart | Justification | Durée | Condition de levée |
| --- | --- | --- | --- | --- |
| V. Gouvernance ouverte d'abord | .NET et ASP.NET Core sont développés pour l'essentiel par Microsoft | Licence MIT, LTS de trois ans, image chiseled sans CVE HIGH qui passe le scan bloquant, persona qui lit du .NET, coût de bascule élevé ; la meilleure option à gouvernance ouverte (Django) reste 8 points derrière | jusqu'à la prochaine révision ci-dessous | une option à gouvernance ouverte qui dépasse A sur la grille de BENCH-018 |

## Condition de révision

Rouvrir si l'une de ces conditions se produit : Microsoft change la licence de
.NET ou d'ASP.NET Core ; une image .NET d'exécution sans shell cesse d'être
publiée ; FastAPI rejoint une fondation ou passe en 1.0 ; Lucas change
l'hypothèse du persona ou la cible du produit ; et au plus tard à la sortie de
Django 6.2 LTS, prévue en avril 2027 (BENCH-018, section 8).

## Sources

| Document | Lu le | Ce qu'il établit |
| --- | --- | --- |
| [BENCH-018](../benchmarks/BENCH-018-langage-api.md) | 2026-12-05 | grille, mesures, coût de bascule, sources de chaque fait |
| [ROADMAP.md](../../ROADMAP.md), GATE 4 | 2026-12-05 | demande et décision de Lucas |
