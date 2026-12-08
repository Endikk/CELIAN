---
name: update
description: Met à jour un projet généré par CELIAN vers le commit du blueprint que porte le plugin, montre les conflits fichier par fichier, puis relance les vérifications.
when_to_use: Le tech lead lance lui-même /celian:update sur un projet déjà généré et committé.
argument-hint: "<dossier du projet>"
disable-model-invocation: true
---

# Mettre à jour un projet

## Règles

- Chaque appel de la CLI s'écrit ainsi, préfixe compris :
  `CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/celian" <commande> ...`.
  Claude Code ne transmet pas `CLAUDE_PLUGIN_DATA` à l'outil Bash. Le lanceur
  se lance par son chemin, avec `bash`, jamais par un `celian` nu.
- Le dossier du projet n'entre dans une commande que s'il ne porte que des
  lettres ASCII, des chiffres, `.`, `_`, `-` et `/`, sans commencer par `-`.
  Sinon, ne lance rien et demande au tech lead un autre chemin, relatif au
  dossier courant au besoin.
- La mise à jour vise toujours le commit de CELIAN que porte le plugin : ne
  passe aucune autre référence.
- Un conflit se résout avec le tech lead : tu peux proposer une résolution, tu
  ne l'appliques qu'avec son accord, fichier par fichier.
- La CLI ne committe ni n'envoie rien, et toi non plus. Aucune commande cloud.

## Durées

Après chaque appel de la CLI, le lanceur imprime `celian: <commande>: N s` :
reprends ce chiffre. Pour la résolution des conflits, lance `date +%s` avant et
après, et annonce la durée.

## 1. Mettre à jour

Le projet doit avoir au moins un commit et un arbre propre ; sinon la CLI
refuse, avec le code 2.

Lance `CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/celian" update <dossier>`.

- Code 0 : la ligne `ok: <dossier>: <sha N> -> <sha N+1>`, ou `already at <sha>`.
  Montre-la, puis lance le skill `check` sur `<dossier>`.
- Code 1 : la spec `celian.spec.yaml` du projet est refusée ; montre les lignes
  `error:`. Rien n'est écrit.
- Code 2 : refus avant écriture, ou échec de Copier ou de Git ; montre la ligne
  `error:` et arrête-toi.
- Code 3 : la mise à jour est écrite, avec des conflits : étape 2.

## 2. Les conflits

Liste chaque fichier des lignes `conflict: <fichier>`. Pour chacun, montre au
tech lead ce qui diffère (`git -C <dossier> diff -- <fichier>`) ; pour un
fichier que la nouvelle version supprime, montre la commande `git restore` que
la CLI donne. Le tech lead résout chaque conflit.

Sur un code 3, la CLI ne change pas l'arbre de référence de `celian check` :
lancé tout de suite, `check` verrait les fichiers mis à jour comme hors de la
zone de l'agent. Une fois tous les conflits résolus :

1. le tech lead committe lui-même la mise à jour et sa résolution, avec un
   message au format Conventional Commits ;
2. relance `CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/celian" update <dossier>` :
   elle répond `already at <sha>` avec le code 0, et repart de l'arbre
   committé pour les vérifications ;
3. lance le skill `check` sur `<dossier>`.

## 3. Après

Après un code 0, le tech lead committe la mise à jour lui-même, avec un
message au format Conventional Commits. Dans tous les cas, il l'envoie quand
il le décide.
