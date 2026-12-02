# Ce qui reste à faire

État au 2 décembre 2026 : la production tourne chaque nuit depuis le
9 septembre, et les 26 fichiers en ligne couvrent 1958-08-01 à 2026-11-30. Ce
que chaque version a livré est dans [CHANGELOG.md](CHANGELOG.md), les repères
du projet et leur raison dans [dev/decisions.md](dev/decisions.md), l'histoire
de la réparation de septembre dans
[dev/plans/2026-09-03_pipeline-repair.md](dev/plans/2026-09-03_pipeline-repair.md).

Ce fichier ne garde que l'avenir : ce qui est fait en sort.

## Publier la première version

La remise en forme du dépôt est terminée, son déroulé est dans
[dev/plans/2026-12-02_repo-hygiene.md](dev/plans/2026-12-02_repo-hygiene.md).
La section « Non publié » du [CHANGELOG](CHANGELOG.md) forme un ensemble
utilisable : le service tel qu'il tourne depuis septembre, et son code remis en
forme. Le numéro prévu est 1.0.0.

Publier, c'est fixer le numéro dans `safran_fairy/__init__.py` et
`CITATION.cff`, dater la section du CHANGELOG, poser le tag `v1.0.0`, puis
mettre le serveur à jour avec les deux gestes que décrit le CHANGELOG et suivre
le run de nuit suivant. Deux points à trancher d'ici là :

- le catalogue annonce `"processing:software": {"safran-fairy": "en
  développement"}` : il pourrait porter le numéro de version, lu dans le code ;
- la version de Python du serveur, à vérifier (`python3 --version`). NCO 5.0.6
  laisse penser à une distribution livrée avec Python 3.10, que
  `pyproject.toml` accepte et que `tests/test_syntax.py` protège.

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

D'après la documentation NetApp, lue par les extraits d'un moteur de recherche
parce que ses pages refusent la lecture automatique, chaque lecture réussie
produit un message d'audit `SGET`
([11.9](https://docs.netapp.com/us-en/storagegrid-119/audit/sget-s3-get.html)),
qui porte le bucket et la clé d'accès, vide pour un accès anonyme. Les
notifications de bucket ne couvrent que la création, la suppression et la
restauration, aucune lecture
([notifications](https://docs.netapp.com/us-en/storagegrid/tenant/understanding-notifications-for-buckets.html)).
Ces journaux d'audit sont vraisemblablement du côté des administrateurs de la
grille, pas du locataire. Non vérifié : si StorageGRID offre au propriétaire
d'un bucket un journal d'accès à la manière d'AWS (`PutBucketLogging`), ou des
statistiques par bucket visibles du locataire.

**L'ordre retenu est d'épuiser d'abord ce que le projet peut faire seul**, sans
solliciter l'infrastructure tant qu'il n'est pas sûr d'en avoir besoin, et sans
construire un service de comptage :

1. interroger le bucket avec les clés du projet, en lecture seule
   (`get_bucket_logging`, et ce que l'API S3 de StorageGRID expose d'autre), ce
   qui demande l'accord de Lou au moment de le faire ;
2. si rien n'en sort, demander à MESO@LR un extrait des `SGET` sur
   `riverly-data-lake/data/safran-fairy/` ;
3. en dernier recours, faire passer les liens par une redirection comptée, ce
   qui change les `href` publiés et ajoute un serveur dont tout dépend.

Quelle que soit la piste, une requête n'est pas un téléchargement : une lecture
à distance fait une requête par plage d'octets, et les noms changent chaque
jour. Compter les `.nc` par variable, par client et par jour.
