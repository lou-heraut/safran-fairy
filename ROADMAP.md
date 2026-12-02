# Ce qui reste à faire

État au 2 décembre 2026 : la production tourne chaque nuit depuis le
9 septembre, et les 26 fichiers en ligne couvrent 1958-08-01 à 2026-11-30. Ce
que chaque version a livré est dans [CHANGELOG.md](CHANGELOG.md), les repères
du projet et leur raison dans [dev/decisions.md](dev/decisions.md), l'histoire
de la réparation de septembre dans
[dev/plans/2026-09-03_pipeline-repair.md](dev/plans/2026-09-03_pipeline-repair.md),
celle de la remise en forme du dépôt dans
[dev/plans/2026-12-02_repo-hygiene.md](dev/plans/2026-12-02_repo-hygiene.md).

Ce fichier ne garde que l'avenir : ce qui est fait en sort.

## Suivre le premier run de nuit en 1.0.0

Le serveur est passé en 1.0.0 le 3 décembre 2026 vers minuit, par les deux
gestes que décrit le [CHANGELOG](CHANGELOG.md) : la première mise à jour a
échoué sur `requirements.txt` comme prévu, la seconde a installé la version.
Il venait de `761cf14`, du 11 septembre.

Le run de 02:00 qui suit est le premier de ce code en production. Ce qui doit
en sortir, par `make service-logs-last-run` : 26 fichiers contrôlés et envoyés,
un catalogue contrôlé et envoyé, aucun arrêt. Puis, sur ce qui est en ligne, un
attribut `history` qui cite `safran-fairy 1.0.0`, et le même numéro dans le
`processing:software` d'un item du catalogue.

## Renommer le dépôt, le paquet et le point d'entrée

`get-data-meteofrance-sim2` pour le dépôt, comme le veut la convention de la
famille `get-data-<plateforme>-<jeu>`, `sim2/` pour le paquet, `sync_sim2.py`
pour le point d'entrée. « SAFRAN Fairy » reste le nom d'usage du service, y
compris dans le préfixe S3 et les identifiants STAC.

**Cela touche le serveur**, et se fait donc avec lui : le service systemd
appelle `main.py` par son nom, et le paquet est importé par ce même nom. Il
faut décider le moment, puis renommer, réinstaller le service et relancer un
run surveillé dans la même intervention. Une question reste ouverte : `sim2/`
fait disparaître `safran_fairy` du code, alors que `safran-fairy` reste dans
les URL publiques.

## Améliorations identifiées, non engagées

- Faire reposer la décision d'envoi sur `file:checksum` plutôt que sur la
  taille, maintenant que le catalogue publié le porte. La comparaison actuelle
  laisserait passer deux contenus de taille rigoureusement identique, ce qui
  est hautement improbable mais n'est pas une preuve.
- Passer `cfchecker` sur les fichiers produits, et faire de ce contrôle une
  partie de `check.py`.
- Refuser à la publication un fichier dont la variable n'est pas déclarée dans
  le fichier de métadonnées. `parse_filename` reconnaît
  `ETP_Q_H0175_QUOT_SIM2_…` comme une sortie valide : un fichier étranger au
  jeu, déposé dans `04_data-output`, partirait sur le S3 et dans le catalogue.
  Rien ne l'y met aujourd'hui, mais rien ne l'empêche.

## Compter les téléchargements, dans un suivi commun à la VM

Ouvert le 2 décembre 2026, devenu un plan le 3 :
[dev/plans/2026-12-03_vm-tracking.md](dev/plans/2026-12-03_vm-tracking.md).
Le stockage ne donne au propriétaire du bucket aucun journal des lectures,
mais le catalogue est la porte de presque tous les téléchargements. Ses liens
passeraient par une redirection sur l'Apache de la VM, qui sert déjà STAC
Browser et card-api, et un outil commun aux services de la VM compterait selon
les règles COUNTER. Rien n'est engagé : la forme de cet outil ne convainc
pas encore Lou, et se discute d'abord (question 1 du plan).
