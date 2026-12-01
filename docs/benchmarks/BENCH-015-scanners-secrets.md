# BENCH-015. Scanner de secrets

| Champ | Valeur |
| --- | --- |
| Identifiant | BENCH-015 |
| Sujet | Scanner de secrets du projet généré (pre-commit et CI sur tout l'historique) et de CELIAN |
| Statut | brouillon |
| Ouvert le | 2026-12-01 |
| Mis à jour le | 2026-12-01 |
| Auteur | [BENCH] |
| Relecteurs | [SECU] pour les licences et les CVE, [FINOPS] pour les coûts |
| Périmètre | Générateur, projet généré sur PC (cluster local), projet généré sur GCP (le scanner tourne en pre-commit et en CI, pas dans le cluster) |
| Choix du PRD | Aucune ligne propre. Principe IX de la constitution, risque R-40 |
| ADR lié | À écrire par [ARCHI] d'après ce rapport |
| Verdict proposé | TruffleHog 3.100.1 : 76/100, devant Kingfisher 2.20.0 (74) et Betterleaks 1.10.1 (72). Écart de 2 points entre les trois : le classement ne tient pas (section 7). gitleaks 8.30.1 éliminé (maintenance annoncée) |

## 1. Contexte

[BENCH] Question posée : quel scanner de secrets remplace gitleaks, que son auteur
a déclaré en maintenance, dans le hook pre-commit et dans le job `secrets (full
history)` de CELIAN et de chaque projet généré.

[BENCH] Ce qui en dépend. Principe IX : la détection tourne en local et en CI sur
tout l'historique. R-40 (ouvert le 2026-11-25) : le README de gitleaks annonce
« Future releases will be security patches only » depuis le 2026-05-21 [S1], et
le critère « aucune release depuis 12 mois » tombe le 2027-03-21. Décision de
Lucas du 2026-11-25 : un benchmark d'au moins gitleaks, Betterleaks, TruffleHog
et Kingfisher, après le golden repo et avant la mise en template, au plus tard
le 2027-03-21. Principes IV (catalogue), V (gouvernance), VI (maintenance) et
VIII (faits datés). ADR-016 : Renovate date les tags de Docker Hub, pas ceux de
ghcr.io ; les images sans date passent par l'approbation manuelle.

[BENCH] Option pressentie : aucune dans le PRD. gitleaks est l'existant et se
note à titre indicatif seulement, puisque la section 3 l'élimine.

[BENCH] Hors champ : la révocation et la cartographie des droits d'un secret
trouvé (Kingfisher, Betterleaks 2 et TruffleHog les proposent), le scan des
images de conteneur, la réécriture d'historique, les scanners SaaS.

## 2. Options étudiées

| Option | En une phrase | Version examinée | Publiée le | Sources |
| --- | --- | --- | --- | --- |
| O1. gitleaks | Scanner d'historique en Go, l'existant de CELIAN | 8.30.1 | 2026-03-21 | [S1], [S2] |
| O2. Betterleaks | Successeur de gitleaks, même auteur, sponsorisé par Aikido | 1.10.1, dernière stable. La 2.0.0-rc.16 (2026-11-27, préversion) se mesure en sensibilité | 2026-11-12 | [S3], [S4] |
| O3. TruffleHog | Scanner de Truffle Security, avec vérification en ligne des secrets | 3.100.1 | 2026-11-23 | [S5], [S6] |
| O4. Kingfisher | Scanner en Rust de MongoDB, avec validation en ligne | 2.20.0 | 2026-11-22 | [S7], [S8] |

[BENCH] Candidats repérés et non étudiés, lus le 2026-12-01. detect-secrets (Yelp,
Apache-2.0) : dernière release 1.5.0 le 2024-05-06 [S9], donc aucune release
depuis 12 mois. Nosey Parker (Praetorian) : dépôt archivé [S10]. ggshield
(GitGuardian) : exige une clé d'API du service pour fonctionner [S11], donc
dépendance à un SaaS. git-secrets (AWS) : dernier tag 1.3.0, aucune release
publiée sur GitHub [S12]. Trivy, déjà dans CELIAN, a un scanner de secrets
([S13]) : son rapport JSON ne contient pas un secret qui n'existe plus que dans
l'historique (M6), donc il ne remplit pas le principe IX. Secretlint : lint de
fichiers, pas d'historique, non lu plus loin.

## 3. Critères éliminatoires

[BENCH] Seuil de release : 2025-12-01, douze mois avant la vérification.

| Option | Licence open source | Ni archivé ni en maintenance | Release de moins de 12 mois | Vérifié le | Résultat |
| --- | --- | --- | --- | --- | --- |
| O1. gitleaks | Oui : MIT [S2], approuvée par l'OSI [S14] | Non : le README annonce « feature complete », « security patches only », commit du 2026-05-21 de l'auteur [S1]. Aucun avis publié depuis, `master` ne reçoit que des montées d'actions (dernier commit 2026-10-23) [S1] | Oui, 8.30.1 le 2026-03-21 (la seule depuis le 2025-12-01) [S2] | 2026-12-01 | Éliminée |
| O2. Betterleaks | Oui : MIT [S3], OSI [S14] | Oui : dépôt actif, dernier push le 2026-11-30 [S3] | Oui, 1.10.1 le 2026-11-12 [S4] | 2026-12-01 | Retenue |
| O3. TruffleHog | Oui : AGPL-3.0 [S5], OSI [S14] | Oui : dernier push le 2026-11-30 [S5] | Oui, 3.100.1 le 2026-11-23 [S6] | 2026-12-01 | Retenue |
| O4. Kingfisher | Oui : Apache-2.0 [S7], OSI [S14] | Oui : dernier push le 2026-11-22 [S7] | Oui, 2.20.0 le 2026-11-22 [S8] | 2026-12-01 | Retenue |

[BENCH] Option éliminée : gitleaks, par le critère de maintenance annoncée. Le
dépôt promet des correctifs de sécurité, mais aucun n'est sorti depuis
l'annonce. R-40 le laissait en place « tant qu'un benchmark n'a pas tranché » :
la décision de le retirer revient à l'ADR. Pour que Lucas voie ce que
l'élimination coûte, gitleaks est mesuré comme témoin et reçoit une note
indicative en section 7, hors classement.

[BENCH] Particularités de licence et de défauts. TruffleHog est sous AGPL-3.0
[S5] : approuvée par l'OSI, et le scanner est un outil lancé, pas une
bibliothèque liée au générateur (Apache-2.0) ni aux projets générés. À lire par
[SECU]. Trois outils sur quatre parlent aux fournisseurs par défaut ou en
option : TruffleHog vérifie chaque secret trouvé auprès du fournisseur, sauf
`--no-verification` [S15] ; Kingfisher valide par défaut, sauf `--no-validate`
[S8] ; Betterleaks ne valide qu'avec `--validate` [S16]. Tout ce rapport est
mesuré hors ligne.

## 4. Mesures

### 4.1 Ce qui est mesuré

[BENCH] Les seuils d'empreinte ont été écrits après la première série de
mesures, et non avant : biais déclaré, repris en section 8. Origine de chaque
valeur : 2 s pour le scan de l'historique de CELIAN (même ordre que le budget
du job CI, 10 minutes, divisé par 300) ; 512 Mio de mémoire maximale (un
seizième d'un portable de 8 Gio, seuil de BENCH-011 et BENCH-014) ; 50 Mo pour
l'archive compressée linux_amd64 (40 s à 10 Mbit/s) ; 1 s de latence pour un
hook pre-commit. Chaque option part de 5 et perd un cran par seuil dépassé.

| ID | Mesure | Unité | Critère alimenté | Script |
| --- | --- | --- | --- | --- |
| M1 | Détection sur un corpus de faux secrets : vrais positifs (14), faux négatifs, faux positifs sur 12 négatifs, secret présent seulement dans l'historique | fichiers | Expérience dev | `tests/bench/bench-015-secret-scanners.sh` |
| M2 | Durée du scan de tout l'historique d'une copie de CELIAN (toutes les références) | s | Empreinte | idem |
| M3 | Mémoire maximale du scan (`/usr/bin/time`) | Mio | Empreinte | idem |
| M4 | Résultats sur l'historique réel de CELIAN, sans secret réel connu : tout résultat est un faux positif | nombre | Expérience dev | idem |
| M5 | Commande pre-commit sur un fichier indexé avec faux secret et sur un fichier propre : code de sortie et latence | s | Expérience dev, empreinte | idem |
| M6 | Trivy (`fs --scanners secret`) trouve-t-il un secret retiré de l'arbre mais présent dans l'historique | oui ou non | Éliminatoire d'usage | idem |

[BENCH] Corpus. Un secret ou un négatif par fichier, trois commits, un secret
écrit puis supprimé (historique seul). Quatorze positifs : paire de clés AWS,
jeton GitHub avec son total de contrôle CRC32 [S17], clés Stripe, Slack (jeton
et webhook), Google, SendGrid, npm, clé privée PEM, JWT, mot de passe générique,
URL Postgres avec mot de passe, jeton GitHub en base64, Secret Kubernetes.
Chaque valeur est dérivée par SHA-256 d'une graine, dans le format documenté du
fournisseur, et n'a jamais été émise : aucun jeton ne figure en clair dans le
dépôt. Deux valeurs sont publiées par leurs fournisseurs eux-mêmes, la paire
AWS d'exemple [S18] et la clé de développement d'Azurite [S19] : les outils les
écartent à raison (clés d'exemple), elles sont comptées à part (« info »).
Douze négatifs : valeurs de remplacement, références `secretKeyRef`, condensats,
sommes de contrôle, blob base64, variables Terraform.

### 4.2 Machine de mesure

| Élément | Valeur |
| --- | --- |
| Modèle | Mac16,7, Apple M4 Pro, 14 cœurs, 24 Gio |
| Système | macOS 27.2.1, binaires darwin_arm64 |
| Alimentation | Batterie, relevée avant et après la série (`versions.tsv`). Écart avec BENCH-014, mené sur secteur |
| Versions mesurées | gitleaks 8.30.1, Betterleaks 1.10.1 et 2.0.0-rc.16, TruffleHog 3.100.1, Kingfisher 2.20.0, Trivy 0.76.2 (déjà installé, non téléchargé) |
| Dépôt scanné | CELIAN au commit `ca77949`, 382 commits sur 72 références, `.git` de 3,8 Mo |
| Charge parasite | Sessions Claude Code et applications de bureau ouvertes |

### 4.3 Protocole

[BENCH] Chaque binaire vient de sa release officielle par `gh release
download`, dans son propre dossier du dossier de travail, et sa somme SHA-256
est comparée à celle figée dans le script (elle égale celle du fichier de somme
de la release, et le condensat que l'API de GitHub publie pour l'archive).
L'attestation SLSA de Kingfisher est vérifiée par `gh attestation verify`
avec la balise de la release, et refusée pour la balise v2.19.1 (contrôle
négatif). Les signatures de TruffleHog (cosign) et de Betterleaks (sigstore) ne
sont pas vérifiées : `cosign` n'est pas installé. Aucun conteneur lancé.

[BENCH] Commandes hors ligne : `git <dépôt> --redact` (gitleaks, Betterleaks),
`git file://<dépôt> --no-verification --results=verified,unverified,unknown`
(TruffleHog), `scan <dépôt> --no-validate --no-dedup --redact` (Kingfisher).
`--no-dedup` : sans lui, Kingfisher fusionne un même secret présent dans deux
fichiers et manque le fichier de l'historique seul. Durée et mémoire : un tour
d'échauffement, puis 5 exécutions entrelacées (un outil après l'autre, 1 s de
pause). Pre-commit : les commandes des fichiers `.pre-commit-hooks.yaml`
des dépôts [S20] et, pour TruffleHog, la commande livrée et une variante hors
ligne ; 5 exécutions par cas. Les rapports ne servent qu'à compter : seuls les
noms de règle et les chemins sont lus.

Pour refaire la mesure :

```bash
tests/bench/bench-015-secret-scanners.sh /chemin/vers/un/dossier/vide
```

[BENCH] Le script (SHA-256
`4dd62209f923809931730cf75e22260979f814c5bd443f989186ed7f318a18e1`) passe
shellcheck et `bash -n`. Il ne lance ni curl, ni python, ni conteneur ; il
n'appelle que `gh` hors du poste. Les séries retenues ont tourné avec une version qui ne diffère que par le nom de deux variables (le hook gitleaks refusait les noms) ; une relance complète du script final donne le même tableau de détection (M1).

### 4.4 Résultats

[BENCH] Mesures lancées le 2026-12-01, sur la machine de la section 4.2.

Détection (M1), sur 14 positifs, 12 négatifs et 1 secret d'historique seul :

| Outil | Positifs trouvés | Faux négatifs | Faux positifs (négatifs) | Historique seul | Valeurs publiées trouvées (sur 2) |
| --- | --- | --- | --- | --- | --- |
| gitleaks 8.30.1 | 13 | URL Postgres | 0 | oui | 1 |
| Betterleaks 1.10.1 | 14 | aucun | 1 (`generic-password` sur `changeme`) | oui | 1 |
| Betterleaks 2.0.0-rc.16 | 13 | URL Postgres | 1 (idem) | oui | 2 |
| TruffleHog 3.100.1 | 10 | Google, PEM, JWT, mot de passe générique | 0 | oui | 0 |
| Kingfisher 2.20.0 | 12 | PEM, mot de passe générique | 0 | oui | 1 |

[BENCH] Un jeton GitHub sans son total de contrôle n'est pas trouvé par
Kingfisher : une première série, avec un jeton sans CRC32, l'a montré, et le
corpus a été corrigé avant les séries retenues. C'est un filtre voulu, et un
biais de corpus évité de justesse.

Historique de CELIAN (M2, M3, M4), médiane de 5 exécutions, 382 commits :

| Outil | Durée médiane | Écart | Mémoire médiane | Résultats (tous faux positifs) |
| --- | --- | --- | --- | --- |
| gitleaks | 0,944 s | 0,130 s | 188,5 Mio | 0 |
| Betterleaks 1.10.1 | 0,490 s | 0,071 s | 157,8 Mio | 12 (5 fichiers de tests, `generic-password`, `generic-credential-uri`) |
| Betterleaks 2.0.0-rc.16 | 0,224 s | 0,030 s | 161,8 Mio | 13 |
| TruffleHog | 1,066 s | 0,105 s | 228,8 Mio | 2 (1 fichier : URL d'un dépôt avec identifiants factices dans un test Rego) |
| Kingfisher | 0,325 s | 0,051 s | 185,8 Mio | 5 (même fichier, sans déduplication) |

[BENCH] Le dépôt est petit : les écarts de durée sont des fractions de seconde
et ne pèsent pas sur la CI. Aucun outil n'a trouvé de secret réel : gitleaks en
trouve 0, ce qui concorde avec le job actuel.

Pre-commit (M5), médiane de 5 exécutions :

| Outil | Fichier avec secret : sortie | Fichier propre : sortie | Latence |
| --- | --- | --- | --- |
| gitleaks | 1 (bloque) | 0 | 0,23 s |
| Betterleaks 1.10.1 | 1 (bloque) | 0 | 0,07 s |
| Betterleaks 2.0.0-rc.16 (par `stdin`) | 1 (bloque) | 0 | 0,05 s |
| TruffleHog, commande livrée (`--results=verified`) | 0 (ne bloque pas) | 0 | 0,70 s |
| TruffleHog, hors ligne | 183 (bloque) | 0 | 0,52 s |
| Kingfisher | 200 (bloque) | 0 | 0,28 s |

[BENCH] Le hook livré par TruffleHog ne bloque que les secrets que le
fournisseur confirme : un faux secret, un secret révoqué ou un format sans
vérificateur passe, et un vrai secret part en clair vers le fournisseur
pendant le commit. Utilisable seulement avec `--no-verification` et
`--results=verified,unverified,unknown`.

[BENCH] M6 : Trivy 0.76.2 signale 11 fichiers de l'arbre de travail et ne
signale pas `old-config.env`, supprimé au troisième commit. Le principe IX
demande l'historique : Trivy ne le remplace pas.

[BENCH] Volumes des archives linux_amd64 (API de GitHub, 2026-12-01) :
gitleaks 8,2 Mo, Betterleaks 1.10.1 10,3 Mo, TruffleHog 36,7 Mo, Kingfisher
24,5 Mo. Binaire décompressé darwin_arm64 : 21,3 ; 24,0 ; 177,8 ; 39,8 Mo.

### 4.5 Garde `textconv`, ajoutée le 2026-12-01

[BENCH] Ajoutée après la décision du DSI, à la demande de l'ADR-017 (condition 2).
Le dépôt scanné déclare dans sa configuration Git un pilote `textconv` pour les
fichiers `*.txt`, qui écrit une ligne dans un fichier témoin. Chaque outil scanne
ce dépôt en mode historique (deux commits) et en mode indexé (une modification
indexée). Un contrôle par `git log -p` et `git diff --cached` prouve que le
pilote tourne quand Git produit un diff. Machine de la section 4.2, sur secteur
cette fois, git 2.54.0 :

| Outil | Historique | Indexé |
| --- | --- | --- |
| Git, contrôle | pilote exécuté | pilote exécuté |
| gitleaks 8.30.1 | pilote exécuté | pilote exécuté |
| Betterleaks 1.10.1 | non exécuté | non exécuté |
| Betterleaks 2.0.0-rc.16 | non exécuté | non exécuté |
| TruffleHog 3.100.1 | non exécuté | pilote exécuté |
| Kingfisher 2.20.0 | non exécuté | non exécuté |

[BENCH] gitleaks et TruffleHog exécutent donc la commande d'un dépôt scanné, ce
que l'avis GHSA-93cv-92xc-php5 reprochait à Betterleaks avant la 1.10.0. Le
corrigé de Betterleaks tient sur les deux modes. gitleaks sert de témoin
positif au niveau de l'outil. Pour rejouer la garde seule :
`STEPS=textconv tests/bench/bench-015-secret-scanners.sh /chemin/vers/un/dossier/vide`.
Le script sort en 5 si un outil exécute le pilote, et en 6 si le contrôle de Git
ne l'exécute pas (alors l'essai ne prouve rien). Son SHA-256 devient
`9be03dce9f1ed4304aac540d7aa24760a0c3f1bfeb57ba4348782ac2fad63df8`. Il passe
shellcheck 0.11.0 et `bash -n`. Une version de Betterleaks antérieure à 1.10.0
n'a pas été lancée : le test n'a donc pas été vu en échec sur l'outil de
l'avis, seulement sur gitleaks et sur TruffleHog.

## 5. Notation par critère

Notes de 0 à 5, points = note × poids / 5 (règles de `TEMPLATE.md`). gitleaks
est éliminé et n'est pas noté ici.

### 5.1 Licence et liberté d'usage, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 5/5 | 15 | MIT, aucune clause pour le générateur ni pour les projets. | [S3], [S14] |
| O3. TruffleHog | 4/5 | 12 | AGPL-3.0, approuvée par l'OSI, sans effet sur un outil lancé en CI. Réserve : un outil sous copyleft fort dans le socle d'un générateur Apache-2.0, à faire relire. | [S5], [S14] |
| O4. Kingfisher | 5/5 | 15 | Apache-2.0, la licence du générateur. | [S7], [S14] |

### 5.2 Gouvernance, poids 15

[BENCH] Aucun des trois n'est dans une fondation. Principe V : un éditeur
unique demande un benchmark et un ADR qui justifient l'écart.

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 2/5 | 6 | Organisation GitHub dédiée, développement « supported by » Aikido, auteur de gitleaks. 299 des commits du dépôt viennent d'un seul compte. | [S3], [S21] |
| O3. TruffleHog | 2/5 | 6 | Truffle Security vend une offre entreprise et finance le projet. Contributeurs de plusieurs employeurs (Truffle, Amazon, Folio3), mais l'éditeur décide. | [S5], [S21] |
| O4. Kingfisher | 2/5 | 6 | Organisation `mongodb`. 1 814 commits d'un seul compte MongoDB, deux comptes MongoDB parmi les 9 premiers contributeurs, d'autres de Nx et Heeler. Politique de sécurité de MongoDB. | [S7], [S21] |

### 5.3 Maturité et adoption, poids 15

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 2/5 | 6 | Dépôt créé le 2026-02-03, dix mois ; la v2 est encore en préversion (16 candidates), la v1 sert de stable. Moteur hérité de gitleaks. Principe VI : pas de projet qui vient de sortir. | [S3], [S4] |
| O3. TruffleHog | 5/5 | 15 | Dépôt de 2016, 29 800 étoiles, image Docker Hub à 13,2 millions de tirages. | [S5], [S22] |
| O4. Kingfisher | 2/5 | 6 | Dépôt créé le 2025-05-08, sept mois, 1 331 étoiles, version majeure 2. Soutenu par un éditeur de bases de données. | [S7] |

### 5.4 Activité et maintenance, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 4/5 | 8 | 22 releases stables depuis le 2025-12-01. Mainteneur principal unique. | [S4] |
| O3. TruffleHog | 5/5 | 10 | 54 releases stables depuis le 2025-12-01, dont 4 en novembre 2026, plusieurs mainteneurs. | [S6] |
| O4. Kingfisher | 4/5 | 8 | 68 releases stables depuis le 2025-12-01, un mainteneur pour 1 814 commits. | [S8] |

### 5.5 Sécurité (CVE, réactivité), poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 3/5 | 6 | Un avis publié, GHSA-93cv-92xc-php5, sévérité haute : exécution de commandes par un `textconv` du dépôt scanné, corrigé en 1.10.0 (2026-11-04), avis du 2026-11-18. Pas de fichier SECURITY.md. Validation désactivée par défaut. Somme signée (sigstore), signature non vérifiée ici. | [S23], [S16] |
| O3. TruffleHog | 3/5 | 6 | SECURITY.md, deux avis dont un de 2026-10-08 (injection de commande par noms de fichier, corrigé en 3.98.0). Vérification en ligne active par défaut : les secrets trouvés partent chez les fournisseurs. Signature cosign non vérifiée ici. | [S24], [S15] |
| O4. Kingfisher | 4/5 | 8 | Aucun avis publié, politique de MongoDB. Attestation SLSA vérifiée de bout en bout, balise comprise, et contre-épreuve refusée. Réserves : validation en ligne par défaut ; le hook `kingfisher-auto` télécharge par `curl` sans somme. Seule la dernière version est supportée. | [S8], [S25] |

### 5.6 Empreinte sur PC, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 5/5 | 10 | 0,49 s, 158 Mio, archive 10,3 Mo, hook 0,07 s : aucun seuil franchi. | M2, M3, M5 |
| O3. TruffleHog | 5/5 | 10 | 1,07 s, 229 Mio, archive 36,7 Mo, hook hors ligne 0,52 s. Aucun seuil franchi, mais le plus lourd des trois (binaire de 178 Mo). | M2, M3, M5 |
| O4. Kingfisher | 5/5 | 10 | 0,33 s, 186 Mio, archive 24,5 Mo, hook 0,28 s. | M2, M3, M5 |

[BENCH] Le critère ne départage pas : les trois passent tous les seuils, écrits
après coup (section 4.1), sur batterie.

### 5.7 Portabilité multi-cloud, poids 10

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 4/5 | 8 | Binaires Linux et macOS en amd64 et arm64, hook `language: golang` qui compile sur le poste. Réserve : la v2 change la ligne de commande, donc une migration est annoncée. | [S4], [S16], [S20] |
| O3. TruffleHog | 4/5 | 8 | Binaires et image Docker Hub, hook `language: golang`. Réserve : le hook livré vérifie en ligne. | [S6], [S20] |
| O4. Kingfisher | 4/5 | 8 | Binaires Linux et macOS, image ghcr.io, hooks `system`, `docker` et script. Réserve : le hook `system` demande d'installer le binaire à part. | [S8], [S20] |

[BENCH] Aucun lien avec un cloud : le scanner tourne dans le dépôt, donc pareil
sur `local` et `gcp`. Critère qui ne départage pas.

### 5.8 Expérience dev et documentation, poids 10

[BENCH] Notes de jugement, fondées sur M1, M4 et M5 et sur la lecture de l'aide
de chaque binaire (essai du 2026-12-01).

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 4/5 | 8 | 14 positifs sur 14, ligne de commande compatible avec gitleaks (mêmes options, même format JSON). Un faux positif sur le corpus, 12 sur l'historique de CELIAN : une liste d'exceptions à écrire. | M1, M4 |
| O3. TruffleHog | 2/5 | 4 | 10 positifs sur 14, hook livré qui ne bloque pas hors vérification, binaire de 178 Mo. 2 faux positifs sur CELIAN. | M1, M4, M5 |
| O4. Kingfisher | 4/5 | 8 | 12 positifs sur 14, zéro faux positif sur le corpus, un fichier faux positif sur CELIAN, rapports JSON, SARIF et visionneuse. Réserve : un format de règles propre et la validation par défaut à couper dans chaque commande. | M1, M4, [S8] |

### 5.9 Coût, poids 5

| Option | Note | Points | Justification | Sources |
| --- | --- | --- | --- | --- |
| O2. Betterleaks | 5/5 | 5 | Gratuit. Temps de migration vers la v2 à prévoir. | [S3] |
| O3. TruffleHog | 5/5 | 5 | Gratuit ; l'offre entreprise n'est pas utilisée. | [S5] |
| O4. Kingfisher | 5/5 | 5 | Gratuit, sans palier payant. | [S8] |

## 6. Grille pondérée

| Critère | Poids | O1. gitleaks | O2. Betterleaks | O3. TruffleHog | O4. Kingfisher |
| --- | --- | --- | --- | --- | --- |
| Critères éliminatoires (section 3) | éliminatoire | éliminée | passe | passe | passe |
| Licence et liberté d'usage | 15 | éliminée | 5/5, 15 pts | 4/5, 12 pts | 5/5, 15 pts |
| Gouvernance | 15 | éliminée | 2/5, 6 pts | 2/5, 6 pts | 2/5, 6 pts |
| Maturité et adoption | 15 | éliminée | 2/5, 6 pts | 5/5, 15 pts | 2/5, 6 pts |
| Activité et maintenance | 10 | éliminée | 4/5, 8 pts | 5/5, 10 pts | 4/5, 8 pts |
| Sécurité (CVE, réactivité) | 10 | éliminée | 3/5, 6 pts | 3/5, 6 pts | 4/5, 8 pts |
| Empreinte sur PC | 10 | éliminée | 5/5, 10 pts | 5/5, 10 pts | 5/5, 10 pts |
| Portabilité multi-cloud | 10 | éliminée | 4/5, 8 pts | 4/5, 8 pts | 4/5, 8 pts |
| Expérience dev et documentation | 10 | éliminée | 4/5, 8 pts | 2/5, 4 pts | 4/5, 8 pts |
| Coût | 5 | éliminée | 5/5, 5 pts | 5/5, 5 pts | 5/5, 5 pts |
| Total | 100 | éliminée | 72 / 100 | 76 / 100 | 74 / 100 |

## 7. Verdict proposé

[BENCH] Option proposée par la grille : TruffleHog 3.100.1, 76 sur 100, deux
points devant Kingfisher (74) et quatre devant Betterleaks (72). C'est un
verdict fragile, et je ne le présente pas comme net.

[BENCH] Pourquoi. TruffleHog gagne 9 points de maturité sur ses deux rivaux
(2016 contre 2025 et 2026, principe VI) et 2 points d'activité. Il perd 3
points de licence et 4 d'expérience dev : AGPL, détection la plus faible du
corpus (10 sur 14), hook livré inutilisable hors ligne. Utilisé hors ligne, il
n'apporte pas sa fonction distinctive, la vérification.

[BENCH] Sensibilité. Un cran de maturité à Kingfisher (3/5, soit 3 points) le
place à 77, devant TruffleHog : sept mois d'existence, un éditeur côté bases de
données et 68 releases par an se défendent en 3 comme en 2. Un cran de
gouvernance pour Kingfisher ou Betterleaks joue pareil. Si l'on compte la
détection pour plus que 10 points, l'ordre s'inverse : Betterleaks 1.10.1
(14 sur 14) et Kingfisher (12) devancent TruffleHog (10). Le verdict repose donc sur
le critère de maturité, et rien d'autre ne le soutient.

[BENCH] Note indicative de gitleaks, hors classement (outil éliminé) : 72/100
(licence 5, gouvernance 1, maturité 5, activité 1, sécurité 3, empreinte 5,
portabilité 4, expérience dev 4, coût 5). Il détecte 13 positifs sur 14, zéro
faux positif sur le corpus et sur CELIAN, et reste le plus silencieux. Aucun
candidat ne l'écrase en détection ou en empreinte ; l'écart tient à sa
maintenance et à sa gouvernance (un seul auteur, plus de développement).

[BENCH] Principe V. Les trois options retenues sont à éditeur unique, sans
fondation. Aucun des quatre scanners étudiés ni des six candidats lus en
section 2 n'est porté par une fondation (CNCF, Linux Foundation, Apache) d'après
leurs dépôts, mais je n'ai pas cherché dans les listes des fondations : à confirmer
par [SECU]. Le choix demande donc une dérogation au principe V, écrite dans l'ADR.
Son contrepoids : le scanner s'exécute en local et en CI, sans donnée client, et se
remplace en changeant une ligne du hook et une du workflow. (Ce paragraphe avait
perdu ses premières et dernières lignes à la fusion de la PR #102. Il est rétabli
le 2026-12-01 d'après les lignes qui restaient, sans fait nouveau.)

[BENCH] Réserves. Betterleaks 2 passe en version stable bientôt (16 candidates
en deux mois) : sa v1.10.1 portera alors un changement de ligne de commande, à
migrer. Si l'ADR choisit un outil qui vérifie en ligne, `--no-verification` ou
`--no-validate` doit figurer dans chaque commande et un test doit le garder (un
secret trouvé ne doit jamais partir chez un tiers pendant un commit). Aucune
somme ni signature de TruffleHog et Betterleaks vérifiée ici (cosign absent).
Prochaine vérification : 2027-03-01, avant la date limite de R-40 du 2027-03-21,
ou dès la sortie de Betterleaks 2.0.0.

[BENCH] Suites. ADR de remplacement de gitleaks par [ARCHI], avec la
dérogation au principe V. Un test de détection du projet généré doit reprendre
le corpus du script (fichiers de tests, pas de jeton en clair). Entrées de
`catalog/` à créer pour l'outil retenu, avec licence, gouvernance, statut, date
et sources. Distribution : le dépôt a déjà le modèle `tests/tools/install.sh`
avec `SHA256SUMS` et un commentaire `# renovate: datasource=github-releases`
(Trivy, OpenTofu) ; les trois outils publient une somme par release, ce qui
évite la question de la date des images de ghcr.io (ADR-016). TruffleHog a de
plus une image sur Docker Hub, que Renovate date ; Betterleaks et Kingfisher
sont sur ghcr.io seulement. Risques à ajouter : jetons envoyés aux
fournisseurs si une option hors ligne saute ; faux positifs de Betterleaks sur
les fichiers de tests, à mettre en exceptions.

## 8. Limites et biais

| Limite | Effet possible sur le verdict | Ce qui la lèverait |
| --- | --- | --- |
| Seuils d'empreinte écrits après la première mesure | La note d'empreinte (5 pour tous) peut avoir été tirée vers le haut ; elle ne départage pas | Fixer les seuils avant mesure dans le prochain benchmark |
| Une seule machine, sur batterie, binaires darwin_arm64 ; la CI tourne en linux_amd64 | Durées propres à ce matériel ; écarts d'ordre de grandeur seulement | Relancer le script sur un runner Linux et sur secteur |
| Historique de 3,8 Mo : durées sous la seconde | Aucun écart de durée ne pèse en CI ; le facteur 30 annoncé par Betterleaks [S3] n'est ni confirmé ni réfuté | Scanner un dépôt de plusieurs gigaoctets |
| Corpus de 14 positifs écrit par [BENCH] | Les formats choisis favorisent peut-être un outil ; le jeton GitHub sans CRC l'a montré | Ajouter des formats, faire écrire le corpus par [SECU] |
| Détection hors ligne uniquement | TruffleHog et Kingfisher perdent leur fonction de vérification, qui réduit les faux positifs | Un essai en ligne, avec de vrais secrets de test, accepté par Lucas |
| Signatures cosign et sigstore non vérifiées | La note de sécurité de TruffleHog et de Betterleaks est prudente | Installer cosign dans le dossier de travail et relancer |
| Notes de gouvernance et de maturité tirées de profils GitHub publics et de dates de dépôt | Une note d'un cran change le classement (section 7) | Une lecture par [SECU] |
| Test `textconv` de gitleaks, TruffleHog et Kingfisher non fait dans la première série | La note de sécurité de gitleaks et de ces outils ignore la faille de l'avis de Betterleaks | Fait le 2026-12-01 : section 4.5 |

## 9. Sources

Toutes lues le 2026-12-01.

| ID | URL | Ce que la source établit | Officielle |
| --- | --- | --- | --- |
| S1 | <https://github.com/gitleaks/gitleaks/blob/master/README.md> | Avertissement « feature complete », « security patches only » (commit 80093b8a du 2026-05-21) ; historique des commits | Oui |
| S2 | <https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1> | Release 8.30.1 du 2026-03-21, MIT, somme de contrôle sans signature | Oui |
| S3 | <https://github.com/betterleaks/betterleaks> | MIT, créé le 2026-02-03, README (Aikido, fonctions, benchmarks du projet) | Oui |
| S4 | <https://github.com/betterleaks/betterleaks/releases> | 1.10.1 du 2026-11-12, stable ; 2.0.0-rc.16 du 2026-11-27 ; 22 stables depuis 2025-12-01 | Oui |
| S5 | <https://github.com/trufflesecurity/trufflehog> | AGPL-3.0, créé en 2016, offre entreprise | Oui |
| S6 | <https://github.com/trufflesecurity/trufflehog/releases> | 3.100.1 du 2026-11-23 ; 54 stables depuis 2025-12-01 | Oui |
| S7 | <https://github.com/mongodb/kingfisher> | Apache-2.0, créé le 2025-05-08, contributeurs | Oui |
| S8 | <https://github.com/mongodb/kingfisher/releases> ; README | 2.20.0 du 2026-11-22 ; 68 stables ; « Scans validate credentials by default » ; attestation SLSA | Oui |
| S9 | <https://github.com/Yelp/detect-secrets/releases> | 1.5.0 du 2024-05-06 | Oui |
| S10 | <https://github.com/praetorian-inc/noseyparker> | Dépôt archivé | Oui |
| S11 | <https://github.com/GitGuardian/ggshield> | Clé `GITGUARDIAN_API_KEY` | Oui |
| S12 | <https://github.com/awslabs/git-secrets> | Tags jusqu'à 1.3.0, pas de release GitHub | Oui |
| S13 | <https://trivy.dev/docs/latest/scanner/secret/> | Scanner de secrets de Trivy ; la page ne dit rien de l'historique | Oui |
| S14 | <https://opensource.org/licenses> | MIT, Apache-2.0 et AGPL-3.0 approuvées | Oui |
| S15 | <https://github.com/trufflesecurity/trufflehog/blob/main/SECURITY.md> ; `trufflehog --help` 3.100.1 | Vérification auprès des fournisseurs par défaut, `--no-verification` | Oui |
| S16 | `betterleaks git --help` 1.10.1 et 2.0.0-rc.16 | `--validation` ou `--validate` à activer ; options compatibles avec gitleaks en v1 | Oui |
| S17 | <https://github.blog/engineering/platform-security/behind-githubs-new-authentication-token-formats/> | CRC32 en base 62 dans les 6 derniers caractères (2021-04-05) | Oui |
| S18 | <https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_access-keys.html> | Paire d'exemple `AKIA…EXAMPLE` | Oui |
| S19 | <https://github.com/Azure/Azurite> (README) | Compte et clé de développement `devstoreaccount1` | Oui |
| S20 | `.pre-commit-hooks.yaml` des quatre dépôts | Commandes et langages des hooks | Oui |
| S21 | API GitHub : contributeurs et profils des 10 premiers de chaque dépôt | Répartition des commits et employeurs déclarés | Oui, donnée publique de profil |
| S22 | <https://hub.docker.com/v2/repositories/trufflesecurity/trufflehog/> et `zricethezav/gitleaks` ; 404 pour `betterleaks/betterleaks` et `mongodb/kingfisher` | 13 192 602 et 47 462 899 tirages ; pas d'image Docker Hub pour les deux autres | Oui |
| S23 | <https://github.com/betterleaks/betterleaks/security/advisories/GHSA-93cv-92xc-php5> | Avis haut du 2026-11-18, corrigé en 1.10.0 | Oui |
| S24 | <https://github.com/trufflesecurity/trufflehog/security/advisories> | GHSA-fg8w-m62h-jvvw (2026-10-08, moyen), CVE-2024-43379 | Oui |
| S25 | <https://github.com/mongodb/kingfisher/blob/main/docs/INSTALLATION.md> ; SECURITY.md | Procédure `gh attestation verify` ; politique MongoDB | Oui |

## 10. Relectures

| Relecteur | Porte sur | Date | Avis |
| --- | --- | --- | --- |
| [SECU] | Licences (AGPL), critères éliminatoires, sécurité | à venir | à venir |
| [FINOPS] | Coût | à venir | à venir |

[SECU] À rendre.

[FINOPS] À rendre.
