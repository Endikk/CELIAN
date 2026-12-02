# Architecture

Ce fichier décrit saas-b2b avec des diagrammes C4 en Mermaid, qui s'affichent sur GitHub. Le blueprint l'écrit depuis `celian.spec.yaml` et le remet à jour à chaque `copier update` : n'y écrivez pas, vos changements seraient remplacés.

## Contexte

```mermaid
C4Context
Person(user, "Utilisateur du produit")
Person(team, "Équipe du projet")
System(project, "saas-b2b", "Projet de référence du blueprint SaaS B2B de CELIAN.")
System_Ext(github, "GitHub, dépôt et CI")
System_Ext(gcp, "Google Cloud")
Rel(user, project, "Utilise")
Rel(team, github, "Pousse le code et ouvre les PR")
Rel(github, project, "Exécute la CI du projet")
Rel(team, gcp, "Applique le plan OpenTofu, depuis son poste, hors CELIAN")
```

## Conteneurs, cible local

```mermaid
C4Container
Person(user, "Utilisateur du produit")
Container_Boundary(cluster, "kind") {
  Container(front, "Front", "React, TypeScript")
  Container(api, "API", ".NET")
  Container(gateway, "Envoy Gateway", "1.10.0")
  ContainerDb(database, "PostgreSQL, image officielle Docker dans un StatefulSet", "18.7")
  ContainerDb(cache, "Valkey, image docker.io/valkey/valkey dans un Deployment de la couche local", "9.1.4")
  Container(secrets, "API Secret de Kubernetes", "1.36.4")
  Container(gitops, "Flux", "2.10.0")
  Container(identity, "Keycloak, image officielle quay.io/keycloak/keycloak en StatefulSet", "26.8.2")
  Container(test_mail, "Mailpit, image docker.io/axllent/mailpit dans un Deployment de la couche local", "1.34.1")
}
Container_Ext(mirror, "zot", "2.1.23")
System_Ext(github, "GitHub, dépôt et CI")
Rel(user, gateway, "Appelle")
Rel(gateway, front, "Route vers l'interface")
Rel(gateway, api, "Route vers l'API")
Rel(front, api, "Appelle l'API")
Rel(api, database, "Lit et écrit")
Rel(api, cache, "Met en cache")
Rel(api, identity, "Vérifie l'identité")
Rel(identity, database, "Stocke les comptes")
Rel(gitops, github, "Lit le dépôt")
```

## Conteneurs, cible gcp

```mermaid
C4Container
Person(user, "Utilisateur du produit")
Container_Boundary(cluster, "Google Kubernetes Engine (GKE), mode Autopilot") {
  Container(front, "Front", "React, TypeScript")
  Container(api, "API", ".NET")
}
Container_Ext(gateway, "Contrôleur Gateway de GKE")
ContainerDb_Ext(database, "Cloud SQL for PostgreSQL", "18")
ContainerDb_Ext(cache, "Memorystore for Valkey", "9.1")
Container_Ext(secrets, "Secret Manager, synchronisé en Secrets Kubernetes par GKE")
Container_Ext(gitops, "Config Sync, service de GKE, cluster inscrit dans une flotte")
System_Ext(github, "GitHub, dépôt et CI")
Rel(user, gateway, "Appelle")
Rel(gateway, front, "Route vers l'interface")
Rel(gateway, api, "Route vers l'API")
Rel(front, api, "Appelle l'API")
Rel(api, database, "Lit et écrit")
Rel(api, cache, "Met en cache")
Rel(gitops, github, "Lit le dépôt")
```
