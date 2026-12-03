# Modèle de données : pipeline de validation blueprint et cible

Spec : [spec.md](spec.md). Plan : [plan.md](plan.md). Aucune base de données :
les entités ci-dessous sont des fichiers du dépôt, des jobs de la CI et leurs
résultats.

## Combinaison

Un couple de cibles et de profil, désigné par un exemple de spec valide.

| Champ | Valeur | Source |
| --- | --- | --- |
| `name` | `local-lite`, `local-standard`, `both-lite`, `both-standard`, `gcp-only` | matrice de `blueprint-matrix`, `.github/workflows/ci.yml` |
| `spec` | fichier de `schema/examples/valid/` ; `both-standard` utilise `golden.yaml` | idem |
| `targets` | `local`, `gcp` ou les deux | la spec de l'exemple |
| `profile` | `lite` ou `standard` ; absent sans cible `local` (D8) | idem |
| `parity` | `yes` avec deux cibles, sinon `no` (S07) | idem |
| `startup` | contrôle de démarrage attendu, voir le tableau suivant | spec, FR-002 à FR-005 |

Règles :

- Toute combinaison hors du tableau est refusée par la CLI (phase 3, inchangé).
- Chaque combinaison a exactement un contrôle de démarrage.

| Combinaison | Statique | Démarrage | Couche `gcp` |
| --- | --- | --- | --- |
| `local-lite` | oui | court | sans objet |
| `local-standard` | oui | court | sans objet |
| `both-lite` | oui | court | identité prouvée avec celle du golden (FR-004) |
| `both-standard` (golden) | oui | bout en bout complet, deux profils | `gcp-on-kind` (E16) |
| `gcp-only` | oui | aucun démarrage local | identité prouvée avec celle du golden (FR-003) |

## Partie de la matrice

Un job de la CI qui joue un contrôle sur une combinaison.

| Champ | Valeur |
| --- | --- |
| `control` | `static`, `boot`, `update` ; l'identité des couches `gcp` est un test de la partie `static` |
| `combination` | une combinaison, ou le couple N, N+1 pour `update` |
| `result` | résultat du job dans GitHub Actions : `success`, `failure`, `cancelled`, `skipped` |
| `message` | sortie lisible en cas d'échec : combinaison, contrôle, fichier, pod ou route (FR-015) |

## Verdict de la matrice

Le job unique que le ruleset exige (FR-006, FR-007).

| Entrée | Effet sur le verdict |
| --- | --- |
| toutes les parties `success` | vert |
| une partie `failure` ou `cancelled` | rouge, la partie est nommée |
| une partie absente, ou dépassée par son délai | rouge, la partie est nommée |
| parties `skipped`, et le filtre des changements dit que la PR ne touche aucun fichier vérifié | vert |
| parties `skipped` pour une autre raison | rouge |

Transitions : aucune. Le verdict se recalcule à chaque run.

## Version du blueprint

Un commit du dépôt de CELIAN qui porte `blueprints/saas-b2b/` et `copier.yml`.

| Champ | Valeur |
| --- | --- |
| `sha` | SHA complet du commit (ADR-002, condition 3) |
| `describe` | ce que Copier écrit dans `_commit` : `<étiquette>-<n>-g<sha abrégé>` (E2-6) |

N et N+1 sont deux versions, N antérieure à N+1. Leur choix exact est dans
[research.md](research.md).

## Fichier de réponses

`.copier-answers.yml` à la racine d'un projet généré.

| Champ | Règle | Source |
| --- | --- | --- |
| `_src_path` | forme acceptée par la mise à jour, sans chemin du poste de génération | FR-011 ; forme dans [research.md](research.md) |
| `_commit` | se résout en un commit du blueprint de CELIAN | ADR-002, condition 4 ; E2-6 |
| réponses | celles de la spec résolue, sans secret | phase 3 |

Validation par la commande de mise à jour, avant toute écriture :

1. Dépôt Git propre, sinon refus.
2. `_src_path` à la forme acceptée, sinon refus qui nomme le champ.
3. `_commit` résolu en un commit du blueprint, sinon refus qui nomme le champ.

## Épreuve de mise à jour

Un projet généré en N, modifié, puis mis à jour vers N+1 dans la CI (FR-010).

| Étape | Attendu |
| --- | --- |
| génération en N | rendu de la combinaison choisie |
| modification d'un fichier du projet que N+1 ne touche pas | conservée après la mise à jour |
| modification d'un fichier resté au blueprint (D3) que N+1 change | listée en conflit, code de sortie d'échec |
| mise à jour vers N+1 | changements du blueprint appliqués hors conflit |
| contrôles statiques du projet | verts, une fois le conflit résolu par l'épreuve |
