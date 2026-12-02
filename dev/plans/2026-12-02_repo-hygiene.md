# Remise en forme du dépôt

État : terminé le 2 décembre 2026, ouvert le même jour.

Mettre le dépôt aux conventions de la famille `get-data`, telles que les
applique déjà `get-data-hydroportail-debit-instantane`, et uniformiser un code
écrit par morceaux, sans rien changer à ce qui est publié. Les rendus ASCII des
journaux restent : ils rendent un journal de nuit lisible d'un coup d'œil.

## Ce qui a été trouvé

Le chantier de septembre avait trois mois de retard sur ce qui était fait, et
la fiche Dataverse décrivait encore un état antérieur. Le code mélange deux
langues : 634 identifiants définis, dont une bonne part en français
(`a_envoyer`, `validateur`, `enveloppe`), et des docstrings tantôt en
français, tantôt en anglais, alors que la règle écrite voulait l'anglais. Il
n'y a ni tests, ni numéro de version, ni `pyproject.toml`. Le client S3 est
construit à l'identique dans quatre fonctions.

## Ce qui a été tranché en route

- **La langue** : ce qui se tape est en anglais, identifiants, commentaires et
  docstrings compris ; ce qui se lit est en français, messages affichés, aide
  des commandes, documentation, commits. Les noms de variables de Météo-France
  et les libellés venus de ses fiches ne se traduisent jamais.
- **L'ETP FAO Hargreaves** sort du dépôt, abandonnée pour ce service.
- **Publier est réservé au serveur**, par `MODE=prod`. Il n'y aura pas de
  bucket de développement : la chaîne se vérifie en local jusqu'au contrôle.
- **L'ordre des paramètres** : les dossiers d'abord, dans l'ordre de la chaîne
  (lu, puis écrit), puis la liste des fichiers à traiter, `None` valant tous
  ceux du dossier, puis les options, nommées. Les fichiers de référence
  (`variables_file`, `grid_file`) sont obligatoires là où leur absence
  sautait un contrôle ou produisait un fichier impossible à géoréférencer.
- **Le client S3** est fait une fois par `main.py`, seulement si une étape
  écrit sur le bucket, et passé à chaque fonction. `upload_s3.py` devient
  `bucket.py`. Un préfixe y est toujours un dossier.
- **Les fonctions qui portent le nom de leur module** (`check`, `build`…)
  restent : c'est l'usage le plus courant d'un paquet, et le seul endroit où
  cela gêne est un test qui doit remplacer une fonction interne de
  `check.py`, ce que `importlib` règle en une ligne.
- **Ce qui change pour l'exploitant** : `--setup` s'arrête en erreur si le
  bucket refuse un réglage, au lieu de l'afficher et de finir sans erreur ; un
  envoi du catalogue qui échoue fait échouer le run, comme celui des données.

## Étapes

- [x] environnement Python recréé : il pointait encore vers l'ancien dossier du
      projet, et ne s'activait plus. Local, rien à committer.
- [x] publication réservée au serveur (`ecaed0a`), avec un cas de
      `verifier_reprise.py` qui le prouve et a été éprouvé en cassant le
      garde-fou.
- [x] ETP Hargreaves retirée (`358bccc`).
- [x] fiche Dataverse : dépôt de code, emprise, description de la grille et
      lien JSON de `data-access.html`, publiés en version 13. Description et
      sujets du dépôt GitHub.
- [x] documentation à la disposition de la famille : `ROADMAP.md`,
      `CHANGELOG.md`, `dev/decisions.md`, le chantier de septembre rangé dans
      `dev/plans/`, `CLAUDE.md` ramené à ce qui ne se déduit pas du code.
- [x] `pyproject.toml` à la place de `requirements.txt`, avec une version
      unique dans le code, que `CITATION.cff` reprendra à la première
      version. Dépendances de développement à part, `pytest` et `pyflakes`.
- [x] tests **avant** de toucher au code, pour qu'ils protègent la suite :
      51 tests, `make tests`. `verifier_reprise.py` est passé sous `pytest`
      (`tests/test_resume.py`, `tests/test_entry_point.py`) et retiré. Éprouvés
      en cassant cinq points, chaque rupture prise : la fenêtre glissante qui
      recouvre un fichier annuel, le contrôle des doublons, l'empreinte d'un
      asset, le garde-fou de publication, l'option `--no_cll_mth`.
- [x] étiquettes des bilans en chaînes, `summary({"rejetés": 0})`, ce qui leur
      rend leurs accents (`82afabf`).
- [x] identifiants en anglais (`9e63732`) : une centaine de noms, repérés par
      le découpeur lexical de Python et non par expression régulière. Pour
      chaque fichier, l'arbre syntaxique d'avant, une fois la table de
      renommage appliquée, est identique à celui d'après ; un second contrôle
      vérifie qu'aucune fonction ne voit deux noms se confondre. Les clés
      `date_debut` et `date_fin` de `parse_filename()` deviennent `first_day`
      et `last_day`.
- [x] docstrings et commentaires en anglais (`0250d3f`), mise en forme
      (`dbb44e7`), tous deux prouvés par l'identité des arbres syntaxiques.
- [x] un test qui refuse la syntaxe de f-string propre à Python 3.12
      (`32e7917`), après qu'un script de mise en forme l'eut produite dans dix
      fichiers sans qu'aucun outil du poste ne le voie.
- [x] un seul client S3, là où huit fonctions le construisaient chacune, et
      non quatre comme relevé plus haut ; des signatures de la même forme ; des
      tests du côté bucket contre un faux client en mémoire (`422d0d0`),
      éprouvés en cassant trois points. Rien de ce qui est publié ne change :
      la chaîne rejouée sur 1958 à 1960 pour les 26 variables, avec le code
      d'avant et celui d'après, catalogue, envoi et purge compris contre un
      bucket simulé, donne 78 fichiers annuels et 26 sorties identiques octet
      pour octet, à l'horodatage de `history` près et à la somme de contrôle
      HDF5 du bloc qui le contient.
- [x] la date des sources lue comme texte par pandas, qui annonçait la lire
      un jour comme une durée depuis 1970 (`0d4d7a5`).
- [x] la première version proposée : sa publication passe dans
      [ROADMAP.md](../../ROADMAP.md), avec ce qu'il reste à trancher d'ici là.

## Où reprendre

Le chantier est terminé, sauf la publication de la version, qui est dans
[ROADMAP.md](../../ROADMAP.md). Restent vrais :

- `--no_cll_mth` : le NCO 5.2.1 du poste de développement n'annote plus
  `cell_methods`, même sans l'option. Seul le serveur, en 5.0.6, montre le
  défaut. `tests/test_build.py` vérifie donc la constante `NCRCAT` elle-même.
- La forme de l'API amont n'est pas testée sur le réseau, mais contrôlée
  chaque nuit par `check_inventory()`.
- Les tests lisent des messages affichés (« en double », « seul MODE=prod ») :
  les reformuler demande de reprendre les tests.
- Les colonnes du fichier de variables (`unite_cf`, `bornes_h`,
  `periode_agregation`) restent en français : ce sont des données, versionnées
  sous un nom daté que `config.json` désigne sur le serveur.

## Ce qui ne se fait pas ici

Le renommage du dépôt, du paquet et du point d'entrée touche le serveur. Il est
dans [ROADMAP.md](../../ROADMAP.md), à décider avec Lou.
