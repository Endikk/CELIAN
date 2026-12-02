# Contrat : le schéma C4 du projet généré

Ajout de Lucas du 2026-12-01 (FR-014, US4). Le projet généré contient `docs/architecture.md`, avec un diagramme de contexte et un diagramme de conteneurs par cible choisie, en Mermaid. Un module Python pur les construit depuis la spec résolue (RS-08) ; le modèle Copier insère le texte.

## Syntaxe permise

Mots-clés lus le 2026-12-01 dans le source de la documentation de Mermaid (`packages/mermaid/src/docs/syntax/c4.md`) : `C4Context`, `C4Container`, `Person`, `Person_Ext`, `System`, `System_Ext`, `SystemDb`, `Container`, `ContainerDb`, `Container_Ext`, `ContainerDb_Ext`, `Container_Boundary`, `System_Boundary`, `Rel`, `BiRel`, `UpdateLayoutConfig`. Le générateur n'emploie que ceux-là. Pas de `UpdateElementStyle` : le style est fixe et la couleur n'est pas un choix du projet.

Un bloc Mermaid s'écrit dans une clôture ```` ```mermaid ```` d'un fichier Markdown, comme GitHub le demande (<https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams>, lu le 2026-12-01).

## Contenu

### Contexte (un seul, pour le projet)

| Élément | Type | Quand |
| --- | --- | --- |
| Utilisateur du produit | `Person` | toujours |
| Équipe du projet | `Person` | toujours |
| Le projet, nommé par `project.name` | `System` | toujours |
| GitHub, dépôt et CI | `System_Ext` | toujours |
| Google Cloud | `System_Ext` | si `gcp` est visée |

Relations : l'utilisateur utilise le projet ; l'équipe pousse sur GitHub, GitHub exécute la CI ; si `gcp` est visée, l'équipe applique le plan sur Google Cloud depuis son poste (aucun appel de CELIAN).

### Conteneurs (un par cible choisie)

Un diagramme `C4Container` par cible. Le titre est une section Markdown au-dessus du bloc, `Conteneurs, cible local` ou `Conteneurs, cible gcp` (D13, E11-2) : `title` ne figure pas dans la liste permise. Une cible que la spec ne nomme ne donne ni section ni bloc. Éléments, par cible :

| Élément | Type | Nommé par |
| --- | --- | --- |
| Utilisateur du produit | `Person` | toujours : constante du module (E11-1) |
| Front | `Container` | « React, TypeScript » : le blueprint, pas le catalogue |
| API | `Container` | « .NET » : le blueprint |
| Passerelle | `Container` | le service du catalogue pour `gateway` sur la cible et le mode |
| Base | `ContainerDb`, ou `ContainerDb_Ext` si le mode est `managed` | le service du catalogue pour `database` |
| Cache | `ContainerDb`, ou `ContainerDb_Ext` si `managed` | le service du catalogue pour `cache` |
| Secrets | `Container` ou `Container_Ext` | le service du catalogue pour `secrets` |
| GitOps | `Container` | le service du catalogue pour `gitops` : en `local` seulement en `standard`, en `gcp` toujours |
| Identité | `Container` | `local` en `standard` seulement |
| Courrier de test | `Container` | `local` en `standard` seulement |
| Miroir de registres | `Container_Ext` | `local` seulement ; composant de `kubernetes-cluster` |
| GitHub, dépôt et CI | `System_Ext` | si GitOps est dessiné : constante du module (D13, E11-1) |

Les éléments dans le cluster sont rangés sous un `Container_Boundary` nommé par le service du catalogue pour `kubernetes-cluster`. Un service en mode `managed` sur `gcp` est `_Ext` : il tourne chez le fournisseur, hors du cluster.

Les libellés « GitHub, dépôt et CI » et « Google Cloud » restent des constantes du module : aucune entrée du catalogue ne les porte, et ce ne sont pas des services d'une cible (D13, E11-5). Le gabarit `architecture.md.jinja` ne les écrit pas : il insère les blocs.

Relations : utilisateur vers passerelle ; passerelle vers front et API ; front vers API ; API vers base, cache et, si présente, identité ; identité vers base ; GitOps lit le dépôt GitHub.

## Règles de déterminisme et de sûreté

- Aucun horodatage, aucun SHA, aucun chemin de poste dans le texte : deux générations donnent le même fichier.
- Les noms de service viennent du catalogue et du `project.name` de la spec, jamais d'une constante du module qui nommerait un produit propre à une cible (principe II). Le test le prouve en rendant le module avec un catalogue dont les noms de service sont remplacés.
- Aucun secret, aucun identifiant de compte (`gcp.project_id` n'y figure pas) ; les libellés sont échappés pour que le texte d'une description ne casse pas la syntaxe (guillemets, accolades, retours à la ligne).
- Les identifiants Mermaid sont dérivés des noms de brique, ASCII, uniques, stables.

## Test de structure (sans rendu)

Le test lit le texte produit et vérifie : le premier mot de chaque bloc est `C4Context` ou `C4Container` ; chaque identifiant est déclaré une seule fois avant sa première relation ; chaque `Rel` relie deux identifiants déclarés ; chaque libellé est sur une ligne ; aucun mot-clé hors de la liste permise. Il tourne sur les cinq combinaisons.

## Ce que la CI ne prouve pas

Que la version de Mermaid de GitHub comprenne `C4Context` et `C4Container` n'est pas établi (H10). Lucas ouvre le fichier du golden repo sur GitHub, une fois poussé, et dit si les diagrammes s'affichent (T088). Repli : un `flowchart` de même contenu, qui garde les conventions C4 (personnes, systèmes, conteneurs, frontières) sans les mots-clés C4.
