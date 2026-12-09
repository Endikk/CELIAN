# CELIAN, version web locale

La même démarche que le plugin Claude Code, dans une page servie par la CLI
sur votre poste, sans API Claude. Le texte que le plugin confie à un agent, celui
des ADR, vient ici de règles écrites à partir de la spec et du catalogue.

## Lancer

Depuis le dossier où vivront les réponses de l'entretien :

```bash
celian web --github-account <votre-compte>
```

Le compte GitHub est facultatif : il sert de proposition pour le dépôt
(`compte/nom`) et les relecteurs. La CLI ne lance pas `gh` pour le trouver.

La commande imprime l'adresse de la page, puis ouvre le navigateur. Le
serveur écoute sur `127.0.0.1` seulement, sur un port libre ; `Ctrl+C`
l'arrête. L'adresse porte, après `#`, un code tiré à chaque lancement et qui
ne sert qu'une fois : la page l'échange contre le jeton de la session. Si
l'onglet le perd, relancez `celian web`.

## Ce que fait la page

- Elle pose les questions de `apps/plugin/data/questions.yaml`, une par
  écran, et écrit les réponses dans `celian-answers.yaml`, comme le plugin.
  Une session commencée dans le plugin se reprend dans la page.
- Pour chaque option, elle montre ce que le catalogue en dit, et l'option
  conseillée avec sa raison, d'après `recommendations.yaml`.
- Pour une question libre (nom, description, dépôt, relecteurs, projet et
  région GCP), elle propose des réponses au lieu de seulement un champ :
  d'abord la valeur par défaut de CELIAN, marquée « proposé par CELIAN »,
  puis des valeurs dérivées de vos réponses précédentes, et enfin « Autre, je
  l'écris », qui ouvre le champ habituel. Le serveur les calcule et les passe
  à la même validation que la saisie ; une proposition refusée n'est pas
  montrée.
  - Description : posée après les choix qui fixent l'architecture, elle reçoit
    des lignes qui la décrivent : API .NET, front React, Postgres, Redis, les
    cibles, le profil local et la charge sur GCP. Les mots de chaque choix
    vivent dans `phrases` de `proposals.yaml`.
  - Région GCP : une courte liste de régions européennes, chacune avec le lieu
    où les données résident. Les noms et les villes viennent de la page
    officielle des régions de Compute Engine, lue le 2026-12-09, et vivent
    dans `proposals.yaml`, avec leur source.
  - Dépôt, relecteurs, identifiant GCP, nom : seulement la valeur dérivée du
    compte GitHub et du nom du projet. Sans `--github-account`, le dépôt n'a
    pas de proposition et garde son champ.
- Elle écrit et valide `celian-spec.yaml`, génère le projet dans un dossier
  absolu absent ou vide, puis écrit ses ADR.
- Elle lance `celian check` en tâche de fond et en montre le rapport, avec
  la commande d'installation proposée par CELIAN quand un outil manque.
- Une fois les vérifications passées, elle fait le premier commit du projet,
  en local, et donne les commandes pour l'envoyer sur GitHub.

## Ce qu'elle ne fait pas

- Elle ne crée aucun dépôt GitHub et n'envoie rien : les commandes
  s'affichent, vous les lancez.
- Elle ne lance aucune commande d'installation, aucune commande cloud, et ne
  déploie rien sur GCP.
- Elle ne charge rien d'ailleurs : pas de CDN, pas de police téléchargée.
- Elle n'écrit pas le texte des ADR avec une IA : relisez-le, il reste le
  vôtre.
