# Module config-sync

Installe Config Sync sur le cluster par la fonction de flotte
`configmanagement`, en version figée et sans mise à jour automatique
(ADR-010). Aucune source n'est déclarée ici : le `RootSync` de
l'environnement est un manifeste de `gcp/k8s/`.

Entrées : `project_id`, `labels`, `membership_id`, `membership_location`.
Sortie : `feature_name`.
