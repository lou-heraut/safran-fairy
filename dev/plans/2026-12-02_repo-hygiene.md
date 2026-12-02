# Remise en forme du dépôt

État : en cours, ouvert le 2 décembre 2026.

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

## Étapes

- [x] environnement Python recréé : il pointait encore vers l'ancien dossier du
      projet, et ne s'activait plus. Local, rien à committer.
- [x] publication réservée au serveur (`ecaed0a`), avec un cas de
      `verifier_reprise.py` qui le prouve et a été éprouvé en cassant le
      garde-fou.
- [x] ETP Hargreaves retirée (`2ad19d3`).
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
- [ ] identifiants en anglais, repérés par le lexer et non par expression
      régulière, chaque fichier contrôlé par comparaison d'arbres syntaxiques :
      seul le nom doit changer. Les libellés de `summary()`, aujourd'hui des
      noms d'arguments sans accents, deviennent des chaînes.
- [ ] uniformiser le code : un seul client S3, des signatures de la même
      forme, docstrings et commentaires en anglais, les mêmes conventions
      d'affichage partout.
- [ ] proposer la première version publiée, quand ce qui précède est fait.

## Où reprendre

L'étape suivante est le renommage des identifiants en anglais, puis
l'uniformisation. Relevé en écrivant les tests, à traiter à ce moment :

- `safran_fairy/__init__.py` exporte des fonctions qui portent le nom de leur
  module (`check`, `build`, `convert`, `split`, `decompress`, `download`,
  `process`) : `safran_fairy.check` désigne la fonction et masque le module,
  d'où le passage par `importlib` dans `tests/test_catalog.py`. À trancher
  avec Lou si on y touche, car `main.py` et le README s'en servent.
- `convert.py`, ligne 155 : pandas annonce que `to_datetime` lira un jour
  `20260801` comme une durée depuis 1970. Convertir la colonne en texte avant.
- `--no_cll_mth` : le NCO 5.2.1 du poste de développement n'annote plus
  `cell_methods`, même sans l'option. Seul le serveur, en 5.0.6, montre le
  défaut. `tests/test_build.py` vérifie donc la constante `NCRCAT` elle-même.
- `verifier_reprise.py` vérifiait aussi la reprise sur une ressource lue en
  direct sur data.gouv.fr. Les tests le font sur une ressource fabriquée, pour
  ne pas dépendre du réseau. La forme de l'API amont reste contrôlée chaque
  nuit par `check_inventory()`.
- Les tests lisent des messages affichés (« en double », « seul MODE=prod ») :
  le renommage ne doit pas toucher aux chaînes, seulement aux noms.

## Ce qui ne se fait pas ici

Le renommage du dépôt, du paquet et du point d'entrée touche le serveur. Il est
dans [ROADMAP.md](../../ROADMAP.md), à décider avec Lou.
