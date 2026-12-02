# Réparation du pipeline après la recomposition de SIM2

État : terminé le 2 décembre 2026. Ouvert le 3 septembre 2026.

Le fichier de travail de la réparation, gardé pour son histoire. Ce qui restait
à faire est passé dans [ROADMAP.md](../../ROADMAP.md), les repères qu'elle a
établis dans [dev/decisions.md](../decisions.md), et les détails chiffrés de
chaque décision sont dans les messages de commit.

## Ce qui s'est passé

Le 31 juillet 2026, Météo-France a recomposé le jeu SIM2 : découpage par année
au lieu de par décennie, disparition des dates dans les noms de fichiers,
disparition du fichier « previous », et recalcul de l'ETP sur toute la
chronique. Le pipeline ne savait pas lire ce format.

Deux conséquences. La production s'est **arrêtée le 4 août**, sur une ligne qui
lisait la date de coupure dans le nom du fichier glissant. Et le dernier lot
publié était **corrompu pour les 26 variables**, chaque fichier contenant la
chronique en double.

La cause profonde n'était pas cette ligne : la fusion reposait sur des `glob`
dont le résultat dépendait de l'ordre des opérations et de l'état du disque. Et
rien ne relisait un fichier avant de le publier. C'est ce que la réécriture
corrige, plus que le symptôme.

## Où elle s'est arrêtée

La production tourne seule. Constaté le 2 décembre sur ce qui est en ligne :
les 26 items du catalogue ont été republiés la nuit même, à 03:15 UTC, et
couvrent tous 1958-08-01 à 2026-11-30. Les deux derniers liens de la fiche
Dataverse ont été corrigés le même jour. L'hygiène du dépôt et les
améliorations non engagées sont passées dans la feuille de route.

```
phase 0   S3 assaini            fait, plus aucun fichier hérité
phase 1   pipeline réécrit      fait
phase 2   validé sur T          fait, identique à la prod sur 24 806 jours
phase 3   rebuild et prod       fait
phase 4   fichier NetCDF        fait
phase 5   catalogue STAC        fait
phase 6   flux et empreinte     fait
phase 7   documentation         fait
phase 8   hygiène du dépôt      reprise le 2 décembre, voir dev/plans/
```

La forme visée, un fichier par variable assemblé depuis les fichiers annuels,
est décrite dans [dev/decisions.md](../decisions.md).

## Ce qui a été fait

### Phase 3, remettre la production en route

- [x] rebuild complet des 26 variables sur le serveur, le 9 septembre.
- [x] vider `data/safran-fairy/` et `stac-data/` des `historical` et `previous`
      hérités. 52 objets et 18,4 Go retirés du premier, les 78 objets de
      l'ancienne arborescence du second partant avec la publication du nouveau
      catalogue.
- [x] publier le catalogue refondu.
- [x] republier le catalogue avec l'emprise corrigée, fait le 9 septembre à
      15:08. Les 26 items portent l'emprise qui couvre les 9 892 points.
- [x] surveiller les exécutions automatiques. Constaté le 2 décembre : le
      catalogue en ligne datait de la nuit, et les fichiers couvraient jusqu'au
      30 novembre.
- [x] reporter dans INSTALL.md les mesures du 9 septembre, à la place des
      estimations faites sur une variable (`752ded6`).
- [x] **reconstruire et republier `ETP`, qui portait un `time_bnds` de trop.**
      Constaté le 2 décembre sur le fichier en ligne, lu à distance : plus de
      `time_bnds`, et `cell_methods` vaut `time: sum` seul.
- [x] déployer la correction de `ncrcat` (`be121f8`). Constaté le 2 décembre
      sur `T` et `TSUP_H` en ligne : une seule méthode par étiquette,
      `time: mean` et `time: maximum`, et aucune sur la coordonnée `time`.

### Le dépôt Dataverse, DOI 10.57745/BAZ12C

La fiche est publique et porte le DOI que le catalogue cite, donc elle prime
sur le reste pour qui arrive par là. Sa version 12, publiée le 9 septembre à
17:47 UTC, a remis à jour l'essentiel. Constaté le 2 décembre par l'API
publique de l'entrepôt.

- [x] **la grille déposée n'était pas la bonne**, 8 813 points, Corse absente.
      Redéposée : `grid-SIM.gpkg` en ligne a la même somme MD5 que
      `resources/grid-SIM.gpkg`, celle de 9 892 points reconstruite depuis le
      CSV le 3 septembre.
- [x] **« Détails des fichiers » décrivait le triptyque.** La description
      présente le fichier unique par variable, et dit que les trois anciens
      ont été retirés le 9 septembre.
- [x] le lien vers le code source pointait sur `github.com/louis-heraut`, qui
      redirige en 301 vers `lou-heraut`. Corrigé dans la description par la
      version 12, et dans le champ « workflowCodeRepository » par la
      version 13, le 2 décembre.
- [x] `data-access.html` présentait l'adresse de navigation comme lisible par
      les machines. Corrigé (`972d70c`) et redéposé, même somme MD5 que le
      fichier du dépôt.
- [x] le lien du même fichier, « Ouvrir le catalogue SAFRAN Fairy (JSON) »,
      pointait sur l'interface de navigation, qui répond une page et non du
      JSON. Deux liens à la place, l'un pour naviguer, l'autre vers le JSON du
      S3, redéposés en version 13 le 2 décembre. La même version a corrigé
      l'emprise, qui s'arrêtait à 50,885° N quand la grille a des points
      jusqu'à 51,121° N, et la description de la grille, dite régulière en
      degrés alors qu'elle l'est en mètres.
- [x] le PDF de description des variables référencé par la fiche est bien la
      documentation à jour, malgré le changement des identifiants de ressource
      en juillet.

### Phase 8, hygiène du dépôt

- [x] **affichages refondus.** Ils supposaient que chaque étape ne tournait
      qu'une fois : depuis la boucle, `tprint` était appelé 210 fois et chaque
      `RÉSUMÉ` portait sur un seul fichier. La phase de traitement passe de
      10 010 lignes à 78, soit 128 fois moins, sans rien perdre.

      `safran_fairy/report.py` porte la règle : une bannière par phase réelle,
      **une ligne horodatée par unité** dans une boucle, un bilan calculé sur
      l'ensemble. Les trois modules de la boucle acceptent `verbose=False` et se
      taisent quand `process` rend compte à leur place. Chaque ligne porte
      l'heure, ce qui manquait pour savoir en relisant un journal quelle étape a
      coûté du temps, et les durées sont mesurées et affichées.

      La progression du téléchargement teste `isatty()` : animée sur un
      terminal, une ligne par fichier dans un journal, ce qui supprime les
      retours chariot empilés.

      Retiré au passage : le bloc de 97 lignes commentées de `upload_s3.py`, et
      l'annonce `142x134 points de grille` que la ligne suivante corrigeait.

### Améliorations faites en route

- [x] vérifier le rendu dans l'instance STAC Browser de
      `catalog.riverly-data-lake.inrae.fr`. C'est ce coup d'œil qui a trouvé
      l'emprise fausse.
- [x] **contrôler le catalogue avant de le publier.** `check.check_catalog()`
      applique sept points, décrits dans `dev/decisions.md`, et
      `main.py --ui` s'arrête si un document est rejeté. Éprouvé sur le
      catalogue publié, accepté, et sur sept défauts fabriqués, tous attrapés,
      dont les deux qui étaient réellement passés en ligne.

## Journal

**2026-09-11, une étiquette que personne n'écrivait.** Le fichier `ETP` publié
déclarait `cell_methods = time: sum time: mean`, deux traitements pour la même
dimension, donc aucun. Aucune ligne du dépôt n'écrit « time: mean » : ni le
code, dans aucune de ses versions depuis février, ni la fiche de variables, qui
a toujours porté `time: sum` pour l'`ETP`.

La recherche a éliminé une à une la conversion, la fiche, le cache, puis la
chaîne d'assemblage rejouée en entier sur les fichiers rapatriés de la
production, qui rendait un fichier propre. Restait la seule chose qui diffère
entre les deux machines : `ncrcat` annote de lui même avec NCO 5.0.6, celui du
serveur, et pas avec la 5.2.1, celle du poste. Le détail est dans CLAUDE.md.

Deux leçons. Un défaut peut n'exister que sur une machine, et le reproduire
ailleurs ne l'infirme pas. Et il a fallu rapatrier les fichiers réels pour le
voir : les fichiers d'essai fabriqués à la main ne le montraient pas non plus,
faute de porter les mêmes attributs.

Ce que le contrôle ne voyait pas, il le voit maintenant : `check.py` refuse une
étiquette qui déclare deux méthodes pour une même dimension, et une étiquette
posée sur une coordonnée. Sur les fichiers publiés le 11 septembre, il rejette
les dix-huit variables concernées et accepte ce que la chaîne corrigée produit.

**2026-09-09, la production est en ligne.** Le rebuild complet est passé, 26
variables assemblées en 2 h 10, contrôlées sans rejet et publiées. Quatre
défauts ont été trouvés en le faisant, tous corrigés le jour même.

Le catalogue plantait après la publication des données, sur une comparaison
entre `None` et une chaîne : le tri supposait qu'un seul nommage était en ligne
alors que le code annonce le contraire deux lignes plus haut. C'était le premier
run à publier le nommage cible à côté des hérités.

L'emprise du catalogue était celle de la France continentale, sans la Corse ni
l'est du domaine, sous un commentaire affirmant qu'elle venait de la grille de
référence. Repérée à l'œil sur la carte de STAC Browser, pas par un contrôle.
Rien ne vérifie l'emprise publiée, c'est une lacune de `check.py`.

Le journal du service n'arrivait qu'à la fin du run : sous systemd la sortie de
Python part par blocs, et pendant deux heures rien ne disait si le run
travaillait ou s'il était mort. Les horodatages posés par `report.py` ne
servaient à rien.

Un assemblage interrompu laissait derrière lui des fichiers que personne ne
ramassait, et dont un seul suffit à bloquer un contrôle du dossier entier.

Ce qui a bien marché : la reprise. Un run coupé par une déconnexion, relancé
tel quel, a repris sans rien refaire d'inutile, 69 sources sur 70 sautées en
onze secondes.

**2026-09-03, deux imports manquants en production.** Une modification par
substitution de texte peut échouer sans rien dire quand son ancre a bougé :
c'est arrivé deux fois de suite, sur `report` puis sur `process`, chacun
découvert en production. La leçon tient en deux points, tous deux consignés dans
CLAUDE.md. Une substitution doit vérifier qu'elle a bien eu lieu. Et la
vérification doit être statique et couvrir tout le fichier, `pyflakes` voyant
d'un coup ce qu'une exécution ne montre que sur le chemin qu'elle emprunte.
`verifier_reprise.py` déroule désormais la chaîne entière par le point d'entrée.


**2026-09-03, mise en production.** Premier essai sur la VM, sur `T` et
`TINF_H`. `check.py` a rejeté les deux sorties : chronique commençant en 2000
et deux trous. Ce n'était pas une régression mais le contrôle faisant son
travail, et la démonstration de ce qui manquait le 4 août.

La cause était une optimisation prématurée dans `main.py` : le traitement ne
portait que sur les fichiers que le téléchargement venait de rapporter. Le
cache ayant été vidé à la main avant la mise à jour, les 58 autres années
n'étaient pas reconverties et l'assemblage a fait ce qu'il pouvait avec 11
années trouées. Corrigé : le parcours porte sur toutes les sources, la règle de
saut le rendant gratuit.


**2026-09-03.** Session entière. Diagnostic, réécriture de la chaîne,
assainissement du S3, validation sur `T` contre le dernier fichier de
production, refonte du fichier NetCDF et du catalogue, optimisations de flux,
documentation. Le détail de chaque décision est dans les commits du jour ; les
constats qui doivent survivre sont dans CLAUDE.md.

Deux découvertes qui ne venaient pas du changement de format et auraient survécu
à la réparation : les fichiers publiés n'étaient géoréférencés pour aucun SIG,
et les items du catalogue étaient invalides depuis l'origine.
