# Journal des versions

Format [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versionnage
[sémantique](https://semver.org/lang/fr/). Le troisième chiffre pour une
correction, le deuxième pour un ajout qui ne change pas les fichiers publiés,
le premier quand leur forme change.

## [Non publié]

Aucune version n'a encore été numérotée. Cette section décrit le service tel
qu'il tourne depuis le 9 septembre 2026, et ce qui a changé depuis.

**Mettre à jour le serveur demande deux gestes, une seule fois.** Vérifier que
`.env` porte `MODE=prod`, sans quoi le run de nuit suivant ne publierait plus.
Et lancer `make update` deux fois : la première échoue en fin de course, parce
qu'elle exécute encore l'ancienne recette, qui installe depuis
`requirements.txt`, retiré au profit de `pyproject.toml`. La seconde installe
depuis le nouveau fichier.

### Modifié

**Un fichier NetCDF par variable, couvrant toute la chronique**, à la place des
trois fichiers `historical`, `previous` et `latest`, retirés du bucket le
9 septembre 2026. La chronique publiée est la concaténation des fichiers
annuels, prolongée par la fenêtre glissante, et le nom du fichier porte sa
couverture. C'est la forme décrite par le [README](README.md).

**Les fichiers sont géoréférencés pour les SIG** : axes tirés de la grille de
référence, 143 colonnes au lieu de 142, coordonnées nommées `latitude` et
`longitude`, système de coordonnées déclaré en WKT. Ils portent des bornes de
fenêtre d'agrégation (`time_bnds`) là où Météo-France en documente une, et des
unités au format udunits.

**Publier est réservé au serveur.** `main.py` refuse les étapes qui écrivent
sur le bucket (`--setup`, `--upload`, `--ui`, `--clean`, et l'exécution sans
option qui les implique) quand `.env` ne porte pas `MODE=prod`.

### Ajouté

Un contrôle bloquant avant toute publication, sur les NetCDF (`check.py`) comme
sur le catalogue STAC (`check_catalog()`). Le dossier des sources tenu comme un
miroir exact de l'amont, avec un arrêt si la forme du dépôt amont change.
Un `pyproject.toml`, qui remplace `requirements.txt` et lit le numéro de
version dans le code, `safran_fairy.__version__`. Une suite de tests (`make
tests`), qui reprend `verifier_reprise.py` et couvre en plus l'inventaire
amont, l'assemblage, chaque défaut que le contrôle doit refuser, le catalogue
et le garde-fou de publication.

### Corrigé

Les items du catalogue STAC, tous invalides avant septembre 2026. L'emprise du
catalogue, qui laissait dehors la Corse et l'est du domaine. L'étiquette
`cell_methods` que NCO 5.0.6 ajoutait à tort en assemblant. Le `time_bnds` que
l'`ETP` portait sans fenêtre documentée.

### Retiré

L'ETP FAO Hargreaves, produite à côté du service sans jamais être publiée, et
les scripts de mesure qui la comparaient à l'ETP de SIM2. `sync_safran.sh`, que
plus rien n'appelait depuis février 2026.
