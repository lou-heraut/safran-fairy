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
- [ ] tests des fonctions pures **avant** de toucher au code, pour qu'ils
      protègent la suite. `verifier_reprise.py` passe sous `pytest`, sauté
      quand les sources réelles ne sont pas sur le disque.
- [ ] identifiants en anglais, repérés par le lexer et non par expression
      régulière, chaque fichier contrôlé par comparaison d'arbres syntaxiques :
      seul le nom doit changer. Les libellés de `summary()`, aujourd'hui des
      noms d'arguments sans accents, deviennent des chaînes.
- [ ] uniformiser le code : un seul client S3, des signatures de la même
      forme, docstrings et commentaires en anglais, les mêmes conventions
      d'affichage partout.
- [ ] proposer la première version publiée, quand ce qui précède est fait.

## Ce qui ne se fait pas ici

Le renommage du dépôt, du paquet et du point d'entrée touche le serveur. Il est
dans [ROADMAP.md](../../ROADMAP.md), à décider avec Lou.
