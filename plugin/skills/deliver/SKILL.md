---
name: deliver
description: Fait le premier commit d'un projet que CELIAN a validé, puis crée le dépôt GitHub et y pousse le projet, seulement après la confirmation explicite du tech lead.
when_to_use: Le tech lead lance lui-même /celian:deliver une fois que les vérifications du projet ont rendu 0.
argument-hint: "<dossier du projet>"
disable-model-invocation: true
---

# Livrer le projet

## Règles

- Chaque appel de la CLI s'écrit ainsi, préfixe compris :
  `CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/celian" <commande> ...`.
  Claude Code ne transmet pas `CLAUDE_PLUGIN_DATA` à l'outil Bash. Le lanceur
  se lance par son chemin, avec `bash`, jamais par un `celian` nu.
- Le dossier du projet n'entre dans une commande que s'il ne porte que des
  lettres ASCII, des chiffres, `.`, `_`, `-` et `/`, sans commencer par `-`.
  Sinon, ne lance rien et demande au tech lead un autre chemin, relatif au
  dossier courant au besoin.
- Rien ne quitte le poste sans la confirmation explicite du tech lead : ni
  création de dépôt, ni envoi. Sans réponse claire, c'est non.
- Jamais d'envoi forcé, jamais d'option qui saute les hooks du projet.
- Les droits sont ceux du tech lead : l'outil `gh` et Git utilisent ses
  identifiants. Ne demande ni jeton ni mot de passe. Si l'outil `gh` n'est pas
  connecté à son compte, dis-lui de le connecter lui-même dans son terminal, et
  arrête-toi.
- Aucune commande cloud.

## Durées

Après chaque appel de la CLI, le lanceur imprime `celian: <commande>: N s` :
reprends ce chiffre. Pour la création du dépôt et l'envoi, lance `date +%s`
avant et après, et annonce la durée de chaque étape.

## 1. Le premier commit

Lance `CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/celian" commit <dossier>`.

- Code 0 : le commit est fait, avec les hooks du projet. Montre-le :
  `git -C <dossier> log --oneline -1`.
- Code 3 : la dernière vérification n'a pas rendu `pass` pour l'arbre courant.
  Lance d'abord le skill `check` ; ne fais pas le commit toi-même.
- Tout autre code : montre le message et arrête-toi.

## 2. Ce qui partirait

1. Lis `project.repository` dans `<dossier>/celian.spec.yaml` : le dépôt
   `compte/nom` proposé. Il ne doit porter que des lettres, des chiffres, `-`,
   `_` et `.`, de part et d'autre d'une seule barre oblique ; sinon, demande un
   autre nom au tech lead.
2. Lance `git -C <dossier> remote`. Si un remote existe déjà, arrête-toi et
   demande au tech lead ce qu'il veut faire.

## Confirmation avant tout envoi

Pose une seule question, puis attends la réponse :

« Je crée le dépôt GitHub `<compte/nom>` en privé, avec tes droits, puis j'y
pousse la branche main du projet. La CI du projet tournera sur ce premier
envoi. Je continue ? »

Propose la visibilité : privé par défaut, public ou interne au choix.

- Réponse non, ou réponse pas claire : ne crée rien, n'envoie rien. Le commit
  reste en local ; donne au tech lead les deux commandes de l'étape 3, pour
  qu'il les lance lui-même quand il voudra.
- Réponse oui : passe à l'étape 3.

## 3. Créer le dépôt et pousser

1. `gh repo create <compte/nom> --private --source=<dossier> --remote=origin`,
   avec `--public` ou `--internal` à la place de `--private` selon la réponse.
2. `cd <dossier> && git push origin main`

Si une commande échoue (droits, nom déjà pris) : montre le message, ne tente
rien d'autre, et rappelle que le commit reste en local. Si tout passe, donne
l'adresse `https://github.com/<compte/nom>` et celle de sa CI,
`https://github.com/<compte/nom>/actions`.

## 4. GCP

Si la spec a la cible `gcp`, ne lance aucune commande cloud. Renvoie au guide
`<dossier>/gcp/README.md` : lis-le, et reprends pour le tech lead ce qu'il dit
des ressources payantes, du budget à fixer d'abord (`gcp/budget/`) et de
l'ordre des étapes. Le déploiement revient au tech lead, sur son projet et sa
facture.
