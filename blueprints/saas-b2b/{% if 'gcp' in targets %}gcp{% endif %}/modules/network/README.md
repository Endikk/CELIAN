# Module network

Le réseau de la pile : un VPC, un sous-réseau avec les plages secondaires de
GKE (`pods`, `services`) et l'accès privé aux services pour Cloud SQL. Avec
`existing_network`, le VPC est lu au lieu d'être créé ; le sous-réseau, la
plage d'appairage et la connexion sont créés dedans.

Entrées : `project_id`, `region`, `name_prefix`, `labels`, `existing_network`.
Sorties : `network_id` (attend la connexion d'accès privé), `subnetwork_id`.
