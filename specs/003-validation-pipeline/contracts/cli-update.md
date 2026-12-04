# Contrat : `celian update`

Spec : FR-008 à FR-011, US3. Décision : [research.md](../research.md), RS-05.
Détail et sources : [R2](../research/r2-mise-a-jour.md), Q5.

## Appel

```text
celian update <dossier> [--blueprint-ref <sha>] [--schema <fichier>] [--catalog <dossier>]
```

| Argument | Sens |
| --- | --- |
| `<dossier>` | racine Git du projet généré |
| `--blueprint-ref` | SHA complet de N+1 ; par défaut, `HEAD` du clone de la CLI, comme `generate` |
| `--schema`, `--catalog` | comme `generate` |

Les réponses sont recalculées depuis `<dossier>/celian.spec.yaml`, contre le
schéma et le catalogue de la CLI, sans entretien (US-011).

## Contrôles avant, dans cet ordre

Tous avant le premier appel à Copier. Un refus n'écrit rien.

1. Planchers de Python, Copier et Jinja2 (existant).
2. `<dossier>` est la racine d'un dépôt Git qui porte au moins un commit.
3. Dépôt propre : aucun fichier modifié, indexé ou non suivi.
4. `.copier-answers.yml`, `celian.lock.yaml` et `celian.spec.yaml` vus par
   `lstat` avant toute lecture : un lien symbolique, qu'il mène dans le projet
   ou hors de lui, un dossier ou un fichier spécial (FIFO) est refusé,
   `error: <fichier>: not a regular file (<nature>)`, sans rien lire de la cible
   (E22-12). Un fichier absent passe au contrôle qui le lit. Puis
   `.copier-answers.yml` présent, lu par le chargeur strict de la CLI.
5. `_src_path` égal à `https://github.com/Endikk/CELIAN.git`.
6. `_commit` à une forme acceptée, résolu dans le clone, égal au `blueprint_sha`
   de `celian.lock.yaml`, ancêtre de N+1.
7. Gardes de la condition 6 de l'ADR-002 sur N+1.
8. `celian.spec.yaml` valide à N+1.
9. N égal à N+1 : `ok: <dossier>: already at <sha>`, code 0, Copier non appelé.

## Appel à Copier

`run_update` avec `vcs_ref=<sha N+1>`, `defaults=True`, `overwrite=True`,
`conflict="inline"`, `unsafe=False`, dans les réglages isolés de la CLI, avec le
contexte Git de RS-05 : redirection de l'adresse publique vers le clone,
protocole `file` seul, configuration Git du poste isolée, cache de Copier jetable,
`GIT_DIR` retiré.

## Contrôles après

1. Fichiers en conflit dans l'index (`--diff-filter=U`).
2. Marqueurs de conflit (`<<<<<<<` suivi d'une espace, `>>>>>>>` suivi d'une espace) dans les seuls fichiers non ignorés que la
   mise à jour a changés.
3. Fichiers `*.rej`, ignorés compris.
4. Fichiers que N+1 supprime alors que l'équipe les avait modifiés : la CLI rend N
   dans un dossier temporaire et compare au contenu d'avant. S'il diffère :
   `conflict: <fichier>: removed by the blueprint, changed by the project`, avec
   `git restore --source=HEAD -- <fichier>` pour le ramener.
5. `celian.lock.yaml` réécrit en entier à N+1, conflit ou non (E17-9, accepté par le DSI le 2026-12-03),
   dans un fichier temporaire du projet puis mis en place par `os.replace` :
   un lien trouvé à sa place est remplacé, jamais suivi (E22-12).

## Sorties

| Code | Sens | Sortie |
| --- | --- | --- |
| 0 | mise à jour faite sans conflit, ou rien à faire | `ok: <dossier>: <sha N> -> <sha N+1>` |
| 1 | `celian.spec.yaml` refusée à N+1, rien d'écrit | erreurs de validation, comme `validate` |
| 2 | refus avant écriture (environnement, dépôt sale, fichier lu qui n'est pas un fichier ordinaire, `_src_path`, `_commit`, verrou, garde) ou échec de Copier ou de Git | une ligne `error: <champ ou étape>: <raison>` |
| 3 | mise à jour écrite, conflits à résoudre | une ligne `conflict: <fichier>` par fichier, sur la sortie d'erreur |

Les codes 1 et 2 gardent le sens de D9. Le code 3 est propre à `update`
(décision du DSI du 2026-12-03). Après un code 2 en cours d'écriture, le message
rappelle que l'arbre était propre et que `git status` liste ce qui a été écrit.
La CLI ne nettoie rien elle-même.
