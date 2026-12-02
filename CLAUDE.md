# Notes pour Claude Code

Comment on travaille ici, et ce qu'il ne faut pas casser. Le reste vit
ailleurs, une seule fois :

```
README.md           les données, pour qui veut s'en servir
INSTALL.md          l'exploitation du service
ROADMAP.md          ce qui reste à faire
CHANGELOG.md        ce qui a été fait, version par version
dev/decisions.md    les repères du projet, avec leur raison et leur date
dev/plans/          les fichiers de travail d'un point devenu trop lourd
```

## Contexte

Dépôt d'une famille, nommée `get-data-<plateforme>-<jeu de données>`. Voisins
dans le dossier parent : `get-data-hubeau-onde`, `get-data-vigieau-secheresse`
et `get-data-hydroportail-debit-instantane`, le plus récent, qui applique déjà
les conventions que celui-ci rattrape. Renommage prévu en
`get-data-meteofrance-sim2`, voir la feuille de route.

Différence assumée : les voisins sont des téléchargeurs qu'on lance à la
demande. Celui-ci est un **service qui tourne chaque nuit** et qui **republie**,
donc avec de l'état persistant sur le disque du serveur et sur le S3, et une
exigence d'idempotence que les autres n'ont pas.

## Conventions

- **Ce qui se tape est en anglais** : identifiants, commentaires, docstrings,
  noms de fichiers, options, cibles. **Ce qui se lit est en français** :
  messages affichés, aide des commandes, documentation, commits. Les noms de
  variables de Météo-France et les libellés de ses fiches ne se traduisent
  jamais, pour rester traçables jusqu'à sa documentation.
- Dans les documents, typographie française : guillemets « », espace avant
  `: ; ! ?`, milliers séparés par une espace, virgule décimale. Aucun tiret
  cadratin ni demi-cadratin.
- **Les affirmations chiffrées sont des mesures**, jamais des estimations : ne
  pas en ajouter sans avoir vérifié, marquer « à mesurer » ce qui ne l'a pas
  été. Les exemples de code du README ont tous été exécutés.
- **Les bannières ASCII des journaux sont voulues** (`report.banner()`) : elles
  rendent un journal de nuit lisible d'un coup d'œil. Ce n'est pas du décor à
  retirer.
- En-tête SPDX en tête de chaque fichier Python.

## Environnement

Le venv est `.python_env/`, à activer avant toute commande. NCO est une
dépendance système, pas Python. `.env` porte `MODE`, `CONFIG_FILE` et les
clés, et seul `MODE=prod` autorise à écrire sur le bucket. Le reste est dans
INSTALL.md.

Le bucket est en lecture publique mais le `ListObjects` anonyme est refusé :
pour savoir ce qui est publié sans les clés, passer par le catalogue STAC.

## Ce qu'il ne faut pas « corriger »

Chaque ligne a sa raison, mesurée, dans [dev/decisions.md](dev/decisions.md).

- Une sortie est la concaténation des fichiers annuels, prolongée par le
  glissant. Aucun `glob` ne décide de ce qui y entre.
- Le traitement parcourt toutes les sources, jamais le seul lot téléchargé.
- `00_data-download` est un miroir exact de l'amont, purgé après le contrôle
  d'inventaire. La forme du dépôt amont ne se décrit que dans `sources.py`.
- `ncrcat` ne s'appelle jamais avec `-A`, et toujours par la constante
  `NCRCAT`, qui porte `--no_cll_mth`.
- Le découpage interne, `128 x 16 x 16`, se décide dans `convert.py` sur les
  fichiers annuels.
- Les axes viennent de la grille de référence, d'où 143 colonnes. Les
  coordonnées géographiques s'appellent `latitude` et `longitude`, le système
  de coordonnées est déclaré en WKT.
- La grille fait autorité dans le CSV de Météo-France, jamais dans les
  shapefiles.
- Huit variables sans `standard_name`, et trois sans fenêtre d'agrégation
  (`ETP`, `SSWI_10J`, `HTEURNEIGEX`) : ce sont des choix, pas des oublis.
- Le catalogue racine conserve les liens `child` qui ne viennent pas d'ici. Un
  catalogue se valide, l'affichage de STAC Browser ne prouve rien.
- Publier est réservé au serveur. `config.json` désigne le même bucket que la
  production, et `main.py` refuse d'y écrire hors de `MODE=prod`.

## Vérifications avant tout commit

Deux imports manquants sont partis en production l'un après l'autre :
`import main` n'exécute pas `main()`, et lancer le script avec une seule option
ne couvre que le chemin de cette option. D'où :

```bash
make tests        # pytest, puis pyflakes pour les noms non définis
```

Les tests marqués `integration` rejouent la chaîne sur trois années réelles
(1958 à 1960) et le point d'entrée en entier, en deux minutes environ. Ils sont
sautés quand ces sources ne sont pas dans `00_data-download` : un test sauté ne
prouve rien. `pytest -m "not integration"` pour un essai rapide en cours de
travail, jamais avant un commit qui touche au code.

Quand le contenu produit peut changer, la chaîne sans publication sur une
variable, puis le géoréférencement : un quart d'heure à cache vide, sans
`--download` (mesuré le 3 décembre 2026). Les cibles `make run-*` passent par
`sudo -u safran-fairy` et ne servent que sur le serveur.

```bash
python main.py --download --decompress --split --convert --build --check --variables T
gdalinfo NETCDF:"04_data-output/T_*.nc":T      # Origin et Pixel Size renseignés
```

`check.py` doit refuser
`04_data-output-prod/T_QUOT_SIM2_latest-19580801-20260802.nc`, conservé comme
cas négatif : chronique dupliquée, axe non monotone. Repères mesurés d'un
fichier sain : premier jour 1958-08-01, grille 134 x 143, 9 892 points non NaN
par pas de temps, une variable en float32 plus `crs`, `latitude` et
`longitude`.

Ne jamais restaurer un fichier depuis une sauvegarde prise avant d'autres
modifications : c'est ainsi qu'une refonte de `process.py` a disparu en silence.
Pour éprouver une régression, casser puis annuler avec `git checkout --`, sur
un fichier sans autre modification en cours : la commande les emporte aussi,
ce qui est arrivé le 3 décembre 2026.

## Licence

Le code est en GPL-3.0-or-later, **les données SIM2 ne le sont pas** (Licence
Ouverte 2.0, Etalab, Météo-France). Ne pas laisser un texte suggérer le
contraire, ni dans le dépôt, ni dans le catalogue, ni dans les attributs NetCDF.
