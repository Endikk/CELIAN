# Essai du parcours du plugin par la CLI (T019, FR-018, SC-007)

Relevé du 2026-12-07 par [QA], étape 36. Écarts de l'étape : E36-1 à E36-12
dans [tasks.md](tasks.md).

## Ce qui a tourné

`claude plugin eval` ne peut pas évaluer les skills aujourd'hui (E36-1).
L'essai joue donc le chemin des skills `start`, `check` et `deliver` avec la
CLI seule, sans Claude Code ni modèle : `scripts/ci/plugin-trial.sh`. Ses étapes suivent les skills : `doctor`, l'entretien
(`answers --pending`, puis `answers --set=<id>=<valeur> --pending` sur la
première question jusqu'à une liste vide, chaque réponse étant la valeur par
défaut de la CLI, sauf les cibles et le profil de la combinaison), `answers
--out`, `generate`, `adr-write`, un texte fixe entre les marques de chaque
ADR à la place du texte de l'agent, `adr-check`, `check --json`, `commit`. Le
compte GitHub est un nom passé à `--github-account` ; `gh` ne tourne pas. Rien
n'est poussé, aucun dépôt n'est créé, aucune commande cloud ne part.

Preuve locale sur `gcp-only`, la seule combinaison sans `local/`, donc sans
`task up` ni kind, en deux passages : le premier au commit `9089b36`, le
second au commit `c31a647`, qui ajoute au script un refus du rapport sans
vérification (E36-3) :

```text
PATH="<scratchpad>/bin:$PATH" CELIAN_PYTHON=<venv du verrou>/bin/python \
  bash scripts/ci/plugin-trial.sh gcp-only <scratchpad>/<dossier neuf>
```

Passage 1 de 12:32:35 à 12:35:47, passage 2 de 12:40:24 à 12:43:15 (heure de
Paris). Code 0 les deux fois, « every step passed ».

Poste : macOS 27.2.1 sur arm64, 14 cœurs, 24 Gio ; Docker 29.8.2 sous
OrbStack (VM de 14 cœurs et 11,7 Gio) ; Python 3.12.15 dans le venv du verrou
de la CLI ; pre-commit 4.7.0 ; dans `<scratchpad>/bin`, Task 3.54.0, OpenTofu
1.13.9, Conftest 0.71.1, kubeconform 0.8.0, kustomize 5.4.2, Trivy 0.76.2 et
Betterleaks 1.10.1 ; kubectl 1.37.1 avec Kustomize 5.8.1. Débit du réseau non
mesuré.

Caches chauds : environnements des hooks dans le cache de pre-commit du poste,
couches de construction de Docker (`CACHED` dans les journaux de U01 et U02).
Les durées de `hooks` et de `test` sont donc des durées à chaud ; au
passage 2, Docker a repris du cache toutes les étapes de U01 et U02 (23
`CACHED`, aucune autre étape au-delà de 0,0 s) : les tests unitaires n'y ont
pas été rejoués, et seule U03 a tourné.

## Durées sur `gcp-only`

Durées du relevé `durations.tsv` de l'essai. Les étapes en secondes entières
viennent de `date +%s` autour de l'appel ; les lignes « dont » sont celles
qu'imprime `generate` et le champ `duration_s` du rapport de `check`.

| Étape | Passage 1 (s) | Passage 2 (s) | Code | Note |
| --- | --- | --- | --- | --- |
| `doctor` | 0 | 0 | 0 | aucun outil absent |
| entretien | 2 | 1 | 0 | 7 questions : `targets`, `project-name`, `project-description`, `repository`, `owners`, `gcp-project-id`, `gcp-region` |
| `answers --out` | 0 | 0 | 0 | spec écrite et valide |
| `generate` | 9 | 9 | 0 | dont `render` 6,329 et 5,970 s, `guards` 1,826 et 1,647 s |
| `adr-write` | 0 | 0 | 0 | 5 ADR |
| texte des ADR | 0 | 0 | 0 | texte fixe, 5 ADR |
| `adr-check` | 0 | 0 | 0 | |
| `check` | 176 | 156 | 0 | `pass`, passage 0 |
| dont `adr-check` | 0,212 | 0,209 | | `pass` |
| dont `hooks-agent` | 0,972 | 0,856 | | `pass` |
| dont `hooks` | 3,608 | 3,419 | | `pass`, à chaud |
| dont `static` | 151,956 | 147,094 | | `pass`, 26 contrôles, S14 et S40 compris |
| dont `test` | 18,120 | 3,683 | | `pass` ; U01 et U02 rejoués au passage 1 seulement |
| `commit` | 5 | 5 | 0 | `5cdecbc`, puis `de8638d` |
| total | 192 | 171 | 0 | de `doctor` à `commit` |

`commit` a tourné avec le vrai pre-commit sur un vrai rendu (E34-8), aux deux
passages :
`pre-commit install --overwrite` a écrit `.git/hooks/pre-commit` et
`.git/hooks/commit-msg`, puis `git commit` a passé les 14 hooks du stade
`pre-commit` et `commitlint` au stade `commit-msg`, tous `Passed` (journal
`.git/celian/logs/0-commit.log` du projet). Chaque projet compte un commit,
581 fichiers suivis, un arbre propre.

## Comparaison au critère des 15 minutes (SC-007, RS-10)

Constat, sans conclusion sur la GATE 6. Les 192 et 171 s de `gcp-only` tiennent dans
les 900 s du critère. Ces chiffres laissent dehors ce que le critère compte : le
temps de la personne qui lit et répond aux sept questions, le premier appel de
`bin/celian` (clone de CELIAN et installation des paquets Python), le texte des
ADR écrit par le modèle, les éventuelles corrections, la création du dépôt et
l'envoi. Ils sont pris à chaud : un premier passage installe les environnements
des hooks et construit les images de U01 et U02 sans cache. Le débit de
10 Mbit/s de SC-007 n'a pas été reproduit.

`static` pèse 79 et 86 % du total (152 s sur 192, 147 s sur 171), sous les 4 min 20 s par rendu
que RS-10 reprend de R2 (Q3), moyenne des cinq rendus sur ce poste. Les
combinaisons avec `local/` ajoutent `task up`, que R2 (Q3) relève sur ce poste
en Wi-Fi à 225 et 262 s à froid en lite, 813 et 940 s à froid en standard : un
`task up` standard à froid a déjà pris, seul, plus que les 900 s du critère. La
mesure de l'essai sur ces combinaisons reste à faire.

## Ce qui reste à mesurer en CI

Les parties `matrix-trial (<combinaison>)` de
`.github/workflows/blueprint-matrix.yml` jouent le même script sur les cinq
combinaisons, `task up` compris là où il y a `local/`, et écrivent le tableau
des durées dans le résumé de leur job. Elles n'ont pas encore tourné : leur
premier passage arrive avec la PR du lot. Restent à relever :

- les quatre combinaisons avec `local/`, `task up` compris, sur un runner neuf,
  donc à froid pour les hooks, les images de test et le démarrage ;
- `gcp-only` à froid, à comparer aux 171 à 192 s à chaud du poste ;
- la durée de chaque partie, à comparer à la cible d'un run de
  `blueprint-matrix` sous 15 minutes proposée à la GATE 4
  (`specs/003-validation-pipeline/matrix-timing.md`) : les parties de l'essai
  enchaînent hooks, statique, tests et démarrage, et risquent de la dépasser
  (E36-10) ;
- les plafonds de `toolrun.TIMEOUTS_S`, que [QA] révise avec ces mesures
  (RS-07, point 2e) : rien n'est changé avant elles (E36-9).

Le parcours dans Claude Code (installation depuis la place de marché, skills,
texte des ADR par le modèle, livraison sur un dépôt de test) reste à T022, par
Lucas.
