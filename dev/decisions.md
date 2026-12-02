# Repères du projet

Ce que le travail a établi et qu'il ne faut pas défaire sans raison. Chaque
repère dit d'où il vient, une date, une mesure, un commit où le détail chiffré
se trouve, et donc ce qui le ferait tomber. [CLAUDE.md](../CLAUDE.md) en garde
une ligne chacun, le raisonnement est ici. Tout ce qui est chiffré a été mesuré
sur les fichiers réels.

## La forme de ce qui est publié

**Un fichier NetCDF par variable, couvrant toute la chronique, nommé avec sa
couverture** (3 septembre 2026, `9b437c0`). Le triptyque `historical`,
`previous`, `latest` qui l'a précédé reposait sur l'idée qu'une partie du passé
était figée, ce que le rythme de révision du producteur contredit (voir « La
source » plus bas). Les fichiers annuels convertis sont la seule source de
vérité, et la sortie en est une pure concaténation, sans état ni mutation :

```
sortie(VAR) = concat(année_1958, …, année_N)
              ++ glissant[ jours strictement postérieurs à fin(année_N) ]
```

Aucun `glob` ne décide de ce qui entre dans une sortie : c'est ce qui avait
produit, le 4 août 2026, une chronique publiée en double pour les 26 variables.

**Publier est réservé au serveur** (2 décembre 2026, `ecaed0a`). Le `config.json`
d'un poste de développement désigne le même bucket que la production, et un
essai de la chaîne complète y remplaçait les fichiers en ligne. `main.py`
refuse donc toute étape qui écrit sur le bucket quand `MODE` ne vaut pas
`prod`. Il n'y a pas de bucket de développement, et il n'en faut pas : la
chaîne se vérifie en local jusqu'au contrôle, qui est ce que la publication
exige.

**L'ETP FAO Hargreaves n'est pas de ce service** (2 décembre 2026). Elle a été
produite à côté, au format du pipeline, sans jamais être publiée, puis
abandonnée. Son dernier état est au commit `ecaed0a`.

## La source

**L'ETP a été recalculée en amont** selon Penman-Monteith FAO-56, sur toute la
chronique depuis 1958, lors de la recomposition du 31 juillet 2026. Toutes les
autres colonnes sont restées identiques au 1e-9 près, et le schéma CSV n'a pas
bougé.

**Aucun nom de fichier source ne porte de date** depuis juillet 2026, et les
identifiants de ressource ont tous changé. `analysis:checksum` n'est pas
exploitable, il manque sur les gros fichiers. La détection de changement repose
donc sur `last_modified` et la taille.

**L'année en cours est révisée en profondeur.** 73 % des mailles de juillet
2026 ont changé entre le 4 août et le 2 septembre. Aucune partie de la
chronique n'est figée, même à quelques semaines.

**Le glissant et le fichier annuel sont d'accord au bit près** sur leur
recouvrement. La règle qui fait primer l'annuel est un départage prudent, pas
une correction.

**Le traitement parcourt toutes les sources, jamais le seul lot téléchargé**
(3 septembre 2026). Le cache peut être incomplet pour d'autres raisons qu'un
téléchargement récent, un run interrompu ou un dossier vidé à la main, et
restreindre au lot a produit, le jour de la mise en production, une chronique
qui commençait en 2000. La règle de saut par fichier rend le parcours complet
gratuit : 6 ms pour 70 sources sur 26 variables.

**`00_data-download` est un miroir exact de l'amont** (3 septembre 2026,
`2592195`). Ce que Météo-France ne publie plus est supprimé au début de chaque
téléchargement, après le contrôle d'inventaire. Sans cela les fichiers
orphelins s'accumulent à chaque recomposition, comme les 8,4 Go laissés par le
découpage par décennie.

**Tout ce qui décrit la forme du dépôt amont vit dans `sources.py`**, et nulle
part ailleurs. `check_inventory()` bloque le téléchargement si cette forme
change : produire une chronique tronquée en silence serait pire qu'un arrêt.

## L'outillage

**`ncrcat -A` écrit un nom d'attribut à l'envers**, `eulaVlliF_` pour
`_FillValue`, avec NCO 5.2.1. La concaténation simple ne le fait pas. Ne pas
utiliser `-A`, et laisser `check.py` refuser les noms inversés.

**`ncrcat` annote `cell_methods` tout seul, et il a tort** (11 septembre 2026,
`be121f8`). Avec NCO 5.0.6, celle du serveur, une concaténation simple ajoute
« time: mean » à l'étiquette de la variable et en pose une sur la coordonnée
`time`. `ncrcat` ne moyenne rien, et CF n'attend pas de `cell_methods` sur un
axe. NCO 5.2.1, celle du poste de développement, ne le fait pas : le défaut
dépend de la machine, et le reproduire ailleurs ne l'infirme pas. Tous les
appels passent par la constante `NCRCAT` de `build.py`, qui porte
`--no_cll_mth`, acceptée par les deux versions. Dix-huit des vingt-six variables
en portaient la trace, les huit autres déclarant déjà « time: mean ». `check.py`
refuse une étiquette qui déclare deux méthodes pour une même dimension, et une
étiquette posée sur une coordonnée.

**`ncrcat` hérite du découpage interne de son premier fichier d'entrée**, et
lui imposer un découpage avec `--cnk_dmn` ne rend pas la main. Le découpage se
décide donc dans `convert.py`, sur les fichiers annuels.

**Le découpage est `128 x 16 x 16`, et c'est la tuile spatiale qui compte**
(3 septembre 2026, `18a0b4f` et `e98fc18`). À tuiles de 16, une profondeur
temporelle de 128 vaut une profondeur de 2 048 sur les chroniques, et rend les
cartes onze fois plus rapides. La profondeur est une constante et non la
longueur de l'année, pour que le résultat ne dépende pas de l'ordre des
entrées.

**Le code reste lisible par Python 3.10** (2 décembre 2026, `32e7917`). Le
poste de développement est en 3.12, qui accepte qu'une f-string réutilise ses
propres guillemets dans un champ de remplacement ; 3.10 refuse alors le fichier
entier. `pyproject.toml` accepte 3.10, et le serveur y est : Python 3.10.12,
constaté le 3 décembre 2026 en l'installant en 1.0.0. Un script de mise en forme
a produit cette syntaxe dans dix fichiers sans qu'aucun outil du poste ne le
voie, d'où `tests/test_syntax.py`. Ce repère tombe si le serveur passe en 3.12
et que `requires-python` le suit.

## Le géoréférencement

Trois pièges indépendants, chacun suffisant à rendre le fichier inutilisable
dans un SIG, tous constatés avec `gdalinfo` et `terra` (3 septembre 2026,
`8c33f2a` et `b6f6c9f`).

**Les axes viennent de la grille de référence, jamais des données.** Une
colonne du rectangle, à x = 68 000 m, ne porte aucun point. La déduire des
données la faisait disparaître et rendait l'axe x irrégulier, ce qui suffit à
faire abandonner le calage à GDAL. D'où 143 colonnes et non 142. Cela garantit
aussi que tous les fichiers annuels partagent la même grille, ce dont `ncrcat`
a besoin.

**Les coordonnées géographiques s'appellent `latitude` et `longitude`.** GDAL
traite toute variable nommée `lat` ou `lon` comme un tableau de géolocalisation
et abandonne alors la géotransformation. Et comme ces tableaux portent des NaN
hors domaine, `gdalwarp -geoloc` échoue aussi.

**`crs_wkt` et `spatial_ref` portent du WKT**, tiré de la base EPSG via pyproj.
Ils valaient la chaîne `EPSG:27572`, que GDAL essaie de lire comme du WKT, d'où
le `ERROR 1: missing [` et une couche sans système de coordonnées.

## La grille de référence

**La grille fait autorité dans `coordonnees_grille_safran_lambert-2-etendu.csv`**
de Météo-France, versionné sous `resources/safran-grille_<date>.csv`, **et
jamais dans les shapefiles**. `SIM2.shp` n'a que 8 813 des 9 892 points, Corse
absente, et `SHP_SIM_FRANCE.shp` en a 8 981 : ce sont des contours de la
France, pas la grille de calcul. `script_create_grid.R` part donc du CSV.

**Un contrôle croisé doit rester vrai** : les 9 892 points du GeoPackage tombent
tous dans une maille renseignée du NetCDF, et le NetCDF en compte exactement
9 892. Les deux emprises coïncident, 56 000 à 1 200 000 en x et 1 613 000 à
2 685 000 en y.

## Les métadonnées

**Prendre la standardisation qui ne coûte rien, s'arrêter là où elle toucherait
au contenu.** Le projet redistribue la donnée de Météo-France dans un autre
format, il ne la retouche pas, et cela vaut aussi pour sa présentation.

Les noms CF sont **vérifiés contre la table officielle**, jamais écrits de
mémoire : la télécharger et l'interroger prend une minute. `units` porte la
forme udunits, `degC` et non `°C`. C'est un changement d'écriture, pas d'unité,
et la forme d'origine reste dans le fichier de variables.

**Huit variables n'ont volontairement pas de `standard_name`** (tranché le
3 septembre 2026) : celles en millimètres, dont l'unité n'est pas convertible
vers l'unité canonique CF en kilogrammes par mètre carré, plus `SWI` et
`SSWI_10J` qui n'ont pas d'équivalent. Leur en donner un imposerait de changer
l'étiquette d'unité. À rouvrir seulement si un utilisateur en exprime le
besoin.

**Les fenêtres d'agrégation se lisent à deux niveaux** (`8c33f2a`). L'étiquette
est documentée, par la fiche `sim-quotidienne-parametres` que `00_data-download`
conserve. Le sens ne l'est pas, mais il suit une règle : la fenêtre est placée
de façon que le maximum de sa durée tombe sur le jour J. Une ]06UTC-06UTC] part
donc du J et déborde de six heures sur le J+1, une ]18UTC-18UTC] part de la
veille, et `TINF_H` est la seule variable dans ce cas. Le sens de ]06UTC-06UTC]
a été établi sur 53 241 jours de fonte nivale, celui de ]18UTC-18UTC] par
corrélation. La règle reproduit les dix-neuf bornes encodées dans la fiche de
variables, 18 heures sur J partout.

**Trois variables n'ont pas de fenêtre du tout, et ce n'est pas un oubli** :
`ETP`, `SSWI_10J` et `HTEURNEIGEX` (9 septembre 2026, `eb08265`). Le cas
d'`ETP` est celui qu'on risque de « corriger » : la fiche Météo-France ne lui
donne que sa formule, là où `EVAP` et `PE` portent « cumul quotidien
]06UTC-06UTC] ». C'est cohérent, la FAO-56 Penman-Monteith se calculant à
partir d'entrées aux fenêtres différentes, `TSUP_H` en ]06UTC-06UTC], `TINF_H`
en ]18UTC-18UTC], `FF`, `HU`, `SSI` et `DLI` en ]00UTC-00UTC] : aucune fenêtre
unique ne la décrit. Ne pas leur rendre le `]06UTC-06UTC]` et le `time_bnds` que
la fiche de variables leur donnait à tort jusqu'au 9 septembre, par analogie
avec leurs voisines.

## Le catalogue

**Valider, ne pas se fier à l'affichage.** Les items publiés avant la refonte
étaient tous invalides, sur `'collection' is a required property`, des mois
durant, sans que personne le voie : STAC Browser est tolérant.

**Le catalogue racine est généré, mais les liens `child` qui ne viennent pas de
ce dépôt sont conservés**, pour qu'un jeu ajouté plus tard ne soit pas effacé.
L'arborescence de `05_catalog/` reproduit celle du bucket sous `stac-data/`.

**Le catalogue se contrôle avant d'être publié** (9 septembre 2026, `5ec0264`),
comme les NetCDF. `check_catalog()` vérifie sept points. Les quatre premiers
viennent chacun d'un défaut constaté, les autres du même raisonnement appliqué
à ce qui n'est pas encore arrivé.

1. **Les documents sont valides** pour le schéma STAC, quand `stac_valid` est
   installé, ce qui reste facultatif.
2. **L'emprise couvre la grille** : la bbox de chaque item contient les 9 892
   points du fichier de référence. Une emprise réduite à la France
   continentale, sans la Corse ni l'est du domaine, a été publiée le
   9 septembre et repérée à l'œil sur la carte.
3. **Une variable déclarée par item, et tous les items attendus.** Un envoi qui
   échoue donnerait sinon un catalogue de 23 items sans que rien ne le dise, et
   une variable étrangère au jeu s'y glisserait sans être vue.
4. **Les assets répondent et font la taille annoncée**, une requête HEAD par
   item. C'est ce qui distingue un catalogue juste d'un catalogue qui décrit
   des fichiers absents.
5. **Chaque asset porte son empreinte.** Le `file:checksum` n'est calculé que si
   la copie locale correspond à l'octet près, et son absence passerait sinon
   inaperçue.
6. **Les liens `child` étrangers survivent** à la régénération du catalogue
   racine.
7. **La licence déclarée est celle des données**, Licence Ouverte 2.0
   d'Etalab, jamais celle du code.
