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

## Compter les téléchargements

Ouverte le 2 décembre 2026, rien n'est tranché. Ni le catalogue ni son
interface de navigation ne voient un téléchargement : les assets pointent
directement sur le S3, et le fichier va du stockage au client. Le stockage
répond `Server: StorageGRID/11.9.0.15`, constaté le 2 décembre.

**Le propriétaire d'un bucket n'a aucun journal des lectures.** La
documentation de StorageGRID 11.9 le tranche, lue le 3 décembre 2026 dans ses
sources publiées sur GitHub
([NetAppDocs/storagegrid-119](https://github.com/NetAppDocs/storagegrid-119)),
parce que le site de NetApp refuse la lecture automatique. La liste des
opérations S3 prises en charge, qui dit ne contenir que celles-là, n'a ni
`PutBucketLogging` ni `GetBucketLogging`
(`s3/quick-reference-support-for-aws-apis.adoc`,
`s3/operations-on-buckets.adoc`). Les notifications de bucket ne couvrent que
la création, la suppression et la restauration
([notifications](https://docs.netapp.com/us-en/storagegrid/tenant/understanding-notifications-for-buckets.html)).
Ce que voit un locataire se limite à l'espace occupé et au nombre d'objets
(`monitor/monitoring-tenant-activity.adoc`).

**Les lectures sont dans le journal d'audit de la grille**, du côté de ses
administrateurs. Chaque lecture réussie y laisse un message `SGET`
([11.9](https://docs.netapp.com/us-en/storagegrid-119/audit/sget-s3-get.html))
qui porte le bucket (`S3BK`), la clé de l'objet (`S3KY`), l'adresse IP du
client (`SAIP`), la taille lue (`CSIZ`), la plage d'octets d'une lecture
partielle avec la taille totale de l'objet (`RANG`), et la clé d'accès, vide
pour un accès anonyme (`S3AK`).

**L'ordre retenu est d'épuiser d'abord ce que le projet peut faire seul**, sans
solliciter l'infrastructure tant qu'il n'est pas sûr d'en avoir besoin, et sans
construire un service de comptage :

1. interroger le bucket avec les clés du projet : fermé par la documentation
   le 3 décembre 2026, il n'y a rien à interroger du côté du locataire ;
2. demander à MESO@LR si les lectures des clients sont auditées, combien de
   temps le journal est gardé, et un extrait des `SGET` sur
   `riverly-data-lake/data/safran-fairy/`. Une adresse IP est une donnée
   personnelle au sens du RGPD (CJUE, Breyer, C-582/14, 2016) : demander les
   adresses tronquées ou hachées, ou des comptes faits de leur côté ;
3. en dernier recours, faire passer les liens par une redirection comptée, ce
   qui change les `href` publiés et ajoute un serveur dont tout dépend.

Quelle que soit la piste, une requête n'est pas un téléchargement : une lecture
à distance fait une requête par plage d'octets, ce que `RANG` permet de
reconnaître, et les noms changent chaque jour. Compter les `.nc` par variable,
par client et par jour.
