# Suivi des services de la VM : usage et santé

État : en conception, ouvert le 3 décembre 2026. Rien n'est appliqué. La
suite attend les réponses de Lou aux questions de la fin, puis se mène étape
par étape, chacune dans le dépôt qu'elle touche.

**Une réserve de Lou, à lever d'abord** (3 décembre 2026) : un petit outil
commun, à part, pour compter selon COUNTER, ne le convainc pas encore
complètement. La capture au frontal et les règles COUNTER ne sont pas en
cause, seulement la forme de ce qui compte. C'est la question 1, à reprendre
ensemble avant toute étape, pour converger.

Ce plan dépasse safran-fairy. Il est né ici, de la question du comptage des
téléchargements, et il couvre tous les services publics de la VM. Il reste ici
tant que la pièce commune n'a pas son dépôt (question 1), qui le reprendra.

## Le besoin

Savoir qui se sert de quoi, pour en faire la preuve d'impact des services
(bilans, dossiers de financement), et savoir que chacun fonctionne, sans que
chaque service réinvente sa façon de compter. Le point de départ est
safran-fairy, dont les téléchargements sont invisibles. card-api compte déjà
son usage, à sa façon. MAKAHO-next viendra sur la même VM.

Le but est un suivi uniforme et modulaire, qui se construit au fur et à
mesure : ni une installation différente par service, ni un outil monolithique.

## Ce qui existe

Relevé le 3 décembre 2026 dans les dépôts, au commit indiqué, et dans les
en-têtes publics des services. Rien n'a été lu sur la VM elle-même.

```
service             forme                         frontal          ce qu'il sait de son usage
safran-fairy        timer systemd, 02:00          aucun            rien : les fichiers partent du S3
catalogue STAC      fichiers statiques            Apache, vhost    stac-browser-access.log, que rien ne lit
card-api            Docker, port local            Apache, proxy    usage-AAAA.jsonl et make stats
MAKAHO-next         Docker, port local, à venir   Apache, proxy    rien encore
```

**safran-fairy.** StorageGRID 11.9, qui porte le bucket, n'offre à son
propriétaire aucun journal des lectures : la liste des opérations S3 prises en
charge, qui dit ne contenir que celles-là, n'a ni `PutBucketLogging` ni
`GetBucketLogging` (`s3/quick-reference-support-for-aws-apis.adoc` et
`s3/operations-on-buckets.adoc` des sources de la documentation). Ce que voit
un locataire se limite à l'espace occupé et au nombre d'objets. Les lectures
sont dans le journal d'audit de la grille (messages `SGET`), du côté de ses
administrateurs, MESO@LR : un extrait ponctuel ne ferait pas un suivi.

En revanche, **le catalogue est la porte de presque tous les
téléchargements**. Les noms des fichiers changent chaque jour, l'adresse de la
veille répond 404, et lister le bucket sans clé est refusé, d'où le README qui
fait demander l'adresse au catalogue. Si l'adresse publiée passe par le
frontal de la VM, le frontal voit les téléchargements.

**Le catalogue** (dépôt `catalog-riverly-data-lake`, commit `17d1b07`). STAC
Browser, servi en fichiers statiques par l'Apache de la VM (`Server:
Apache/2.4.52 (Ubuntu)`, en-tête relevé le 3 décembre). Son vhost, généré par
`make configure-apache`, écrit `stac-browser-access.log` au format `combined`,
adresses IP en clair. C'est une application d'une seule page : seule une
arrivée directe sur une adresse est journalisée, pas la navigation qui suit.

**card-api** (commit `dfc3887`). FastAPI dans Docker, sur un port local,
derrière le même Apache. Son vhost, généré par `make apache`, ne déclare aucun
`CustomLog` : sous Ubuntu, ses requêtes tombent alors dans
`other_vhosts_access.log`, si la configuration `other-vhosts-access-log` est
active, ce qui est le défaut (constaté sur le poste de développement, à
vérifier sur la VM). Le service tient son propre journal
(`src/card_api/usage.py`) : une ligne JSON par requête comptée, l'IP remplacée
par un hachage salé de douze caractères, l'endpoint, sans le logiciel client.
`make stats` en tire un tableau en terminal, dont un nombre d'utilisateurs par
mois compté sur ces hachages. Aucun filtrage des robots ni des doubles clics.

Sa santé se lit à `/v1/health`. `scripts/veille_sante.py` est une sonde à
lancer hors de la VM, avec alerte par ntfy, que rien ne lance encore. Sa
feuille de route remet à plus tard « une surveillance commune à ses services,
à part (un outil du genre Uptime Kuma) ».

**MAKAHO-next.** Sera déployé sur la même VM, derrière le même Apache (sa
décision 8, chantier M10 de sa feuille de route). Il s'annonce à card-api
sous son propre nom (`USER_AGENT`, `src/makaho/card_client.py`).

**Les journaux d'Apache** sont tournés chaque jour et gardés 14 jours, le
défaut d'Ubuntu (`/etc/logrotate.d/apache2`, constaté sur le poste de
développement, à vérifier sur la VM).

## Ce que disent les références

**La règle de comptage existe déjà : le code de pratique COUNTER pour les
données de recherche** (version 1.0.1, section 10, lue le 3 décembre), que
suivent DataCite et Dataverse sous le nom de Make Data Count. L'adopter rend
les chiffres comparables aux leurs, et c'est une règle écrite plutôt qu'une
invention. Ce qu'il dit :

- une requête compte si elle aboutit (200 et 304)
- deux accès à la même adresse par le même utilisateur à moins de
  30 secondes n'en font qu'un, l'utilisateur étant, sans compte ni cookie, le
  couple adresse IP et logiciel client
- les uniques se comptent par session d'une heure : ce couple, la date et
  l'heure
- les robots d'indexation sont écartés par une liste, sous-ensemble de la
  liste COUNTER-Robots, qui **ne doit pas** contenir les clients d'usage
  général des chercheurs (python, curl, wget, Java)
- l'accès par script est compté, et marqué comme tel (`Access_Method=Machine`)
- deux mesures : la consultation de la description (`Investigations`) et
  l'obtention de la donnée (`Requests`)

**La liste COUNTER-Robots ne s'emploie pas telle quelle.** Mesuré le
3 décembre sur ses 327 motifs : elle classe en robots `curl/8.5.0`,
`python-requests/2.32`, `python-httpx/0.28.1`, `python-urllib/3.12`,
`Wget/1.21` et `okhttp/4`, c'est-à-dire les clients du README de safran-fairy
et de la plupart des scripts qui appellent card-api. `GDAL/3.8.4`,
`netCDF-C/4.9`, `R (4.4.1 …)` et `MAKAHO/…` passent. Elle sert, une fois
retirés les motifs qui attrapent ces clients (`curl\/`, `libcurl`, `python`,
`urllib`, `Wget`, `httpx`, `okhttp`), comme l'a fait le Counter Processor de
CDL en la scindant en robots et en machines.

**L'implémentation de référence n'est plus maintenue.** Le Counter Processor
(CDLUC3) est archivé depuis mars 2024, et attend un format de journal propre à
DataCite. On en reprend les règles, pas le code.

**Apache sait tenir un journal commun à tous ses sites.** `GlobalLog`,
disponible depuis Apache 2.4.19, s'applique à tous les vhosts, y compris ceux
qui ont leur propre `CustomLog`. La VM est en 2.4.52. Un seul fichier de
configuration suffit, sans retoucher aucun vhost, ni ceux que certbot a copiés
pour le HTTPS.

**La CNIL** borne à 25 mois la conservation des données de mesure d'audience,
et attend des statistiques anonymes. Les journaux de serveur ne posent pas de
cookie, mais une adresse IP reste une donnée personnelle : la durée et la
forme se valident avec le délégué à la protection des données d'INRAE.

**Une tâche planifiée sur GitHub s'arrête seule** : dans un dépôt public, elle
est désactivée après 60 jours sans activité du dépôt.

**Les outils existants, et ce qu'ils feraient de ce besoin :**

- GoAccess, paquet Ubuntu, analyse les journaux d'Apache en rapport HTML, IP
  anonymisables. Bon tableau d'exploitation (erreurs, robots, trafic), mais ni
  règles COUNTER ni lecture des adresses en jeux de données, et un défaut
  signalé sur la reprise de ses totaux d'une rotation à l'autre
- Matomo, avec son import de journaux : PHP et MySQL à tenir, pour quelques
  services
- GoatCounter, avec son import de journaux : un serveur de plus, pensé pour
  des pages vues
- Uptime Kuma et Gatus, pour la disponibilité. Gatus se configure par un
  fichier versionné, ce qui convient mieux à la façon de travailler ici. L'un
  comme l'autre ne vaut que hors de la VM : une veille installée sur la VM
  meurt avec elle, comme le dit `veille_sante.py`

## La proposition

Trois idées la tiennent.

1. **Capter une fois, au frontal.** Tout ce qui est public sur la VM passe par
   Apache. Un seul format de journal, déclaré une fois pour toute la VM, donne
   à chaque service la même matière, sans qu'aucun ait à écrire son journal
   d'accès.
2. **Compter avec une règle reconnue.** Les règles COUNTER, appliquées par un
   seul petit outil, valent pour tous les services.
3. **Garder le métier dans chaque service.** L'outil commun ne sait rien des
   services. Chacun déclare, dans un petit fichier versionné avec son code,
   comment lire ses adresses : laquelle est un téléchargement, quel morceau
   désigne l'élément compté. card-api garde son journal pour ce qu'Apache ne
   voit pas.

Ni démon, ni base de données, ni interface web pour commencer : des fichiers,
une tâche de nuit, un tableau en terminal. Chaque module se pose seul, et les
suivants s'ajoutent sans reprendre les premiers.

```
                          la VM
   internet ──▶ Apache, frontal unique
                  GlobalLog : un journal, un format, tous les sites
                  ├─ catalog.riverly-data-lake.inrae.fr    STAC Browser
                  │    └─ /data/…   redirection vers le S3, les téléchargements
                  ├─ card-api.riverly.inrae.fr             proxy vers Docker
                  └─ MAKAHO-next, à venir                  proxy vers Docker
                         │
                         ▼  chaque nuit
                  outil de comptage, dépôt commun, bibliothèque standard
                    lit le journal commun de la veille
                    lit services.d/*.json, une déclaration par service
                    applique les règles COUNTER
                    écrit par service des comptes par jour, sans IP
                    make usage : le tableau en terminal

   hors de la VM ─▶ sonde commune, cron et ntfy
                    /v1/health de card-api, accueil du catalogue,
                    fraîcheur du catalogue de safran-fairy, redirection
```

### Module 1 : la capture

Un fichier `vm-usage.conf` (dans `conf-available` d'Apache), activé par
`a2enconf`. Il déclare un `LogFormat` et un `GlobalLog` vers
`${APACHE_LOG_DIR}/vm-usage.log`. Les champs : horodatage ISO avec fuseau,
vhost (`%v`), adresse du client (`%a`), méthode, chemin et requête, statut
final (`%>s`), octets (`%B`), durée (`%D`), en-tête `Range`, référent,
logiciel client. L'en-tête `Range` distingue une lecture partielle à distance
d'un téléchargement entier.

La rotation est celle d'Ubuntu, qui couvre `/var/log/apache2/*.log` : les IP
en clair ne vivent que 14 jours.

### Module 2 : le comptage

Un outil en Python, bibliothèque standard seule, lancé chaque nuit par un
timer systemd après la rotation des journaux, sous un utilisateur à lui,
membre du groupe `adm` pour lire les journaux d'Apache. La VM est en
Python 3.10, sans `tomllib` : les déclarations sont en JSON.

Pour chaque ligne de la veille, la déclaration qui correspond au vhost et au
chemin donne le service, l'élément et la mesure (`request` ou
`investigation`). Une ligne qu'aucune déclaration ne réclame est ignorée.
Viennent ensuite les robots écartés, les doubles clics fondus, les sessions
formées d'un hachage salé de l'IP et du logiciel client, avec la date et
l'heure, et l'accès marqué `machine` ou `regular` selon le logiciel client.

La sortie : par service, un fichier CSV par année, une ligne par jour,
élément, mesure et mode d'accès, avec le total et le nombre de sessions
uniques. Ni IP ni hachage n'y entrent, ce sont des comptes anonymes. Rejouer
un jour réécrit ses lignes : l'outil est idempotent, comme le reste.

La déclaration de safran-fairy, par exemple :

```json
{
  "service": "safran-fairy",
  "rules": [
    {"vhost": "catalog.riverly-data-lake.inrae.fr",
     "path": "^/data/safran-fairy/(?P<item>[A-Za-z0-9_]+)_QUOT_SIM2_[0-9]{8}-[0-9]{8}\\.nc$",
     "metric": "request"}
  ]
}
```

L'élément compté est la variable, pas le nom du fichier, qui change chaque
jour.

### Module 3 : la santé

Une sonde hors de la VM, qui généralise `veille_sante.py` de card-api :
bibliothèque standard, alerte par ntfy, silencieuse quand tout va bien. Une
liste de contrôles par service :

- card-api : `/v1/health`, jugé par sa fonction `anomalie`
- le catalogue : son accueil répond
- safran-fairy : la fin de l'intervalle temporel de sa collection a au plus
  trois jours de retard sur la date du jour (le 2 décembre, les fichiers
  allaient jusqu'au 30 novembre). Le run de nuit ne publie le catalogue
  qu'après ses contrôles, donc un catalogue frais dit que le run a abouti
- une fois posée, la redirection `/data/` répond 302

Gatus prendra le relais si une page d'état devient utile.

### Qui fait quoi, et où

- **Un dépôt commun, nouveau** (question 1) : `vm-usage.conf`, l'outil de
  comptage et sa liste de robots, la sonde, et un Makefile avec une cible par
  module
- **catalog-riverly-data-lake** : une règle de redirection générique,
  `/data/…` vers `riverly-data-lake/data/…` sur le S3, valable pour tous les
  jeux du lac et pas seulement SIM2. C'est le frontal du lac, la règle lui
  revient
- **safran-fairy** : les liens du catalogue par l'adresse du lac (une clé de
  configuration), le contrôle du catalogue qui suit la redirection, le README
  en `curl -LO` avec ses exemples rejoués, sa déclaration, une version 1.1.0
- **card-api** : ce qu'il choisira, à partir du message du 3 décembre déposé
  dans son `dev/messages/`
- **MAKAHO-next** : sa déclaration, le jour de son déploiement

### Ce qui est écarté, et pourquoi

- Matomo et GoatCounter : un serveur et une base à tenir, pour un besoin que
  des fichiers couvrent
- Un traceur JavaScript dans STAC Browser : il ne voit pas les
  téléchargements, et poserait un cookie
- Uptime Kuma ou une sonde sur la VM : ils tomberaient avec elle
- Le Counter Processor : archivé, et lié au format de DataCite
- La liste COUNTER-Robots brute : elle écarterait les utilisateurs de curl et
  de Python
- Un extrait du journal d'audit de la grille, demandé à MESO@LR : il ne fait
  pas un suivi. Il reste possible pour un bilan rétroactif

GoAccess n'est pas écarté : c'est un complément d'exploitation, plus tard, sur
le même journal commun.

## Étapes

Chaque étape se pose et se vérifie seule. « Lou » marque un geste sur la VM,
que Claude prépare sans le faire.

1. **Les réponses de Lou** aux questions ci-dessous, la première d'abord.
   Les étapes qui suivent sont écrites pour un outil commun : les
   récrire si une autre forme est retenue.
2. **La capture.** `vm-usage.conf` dans le dépôt commun. Lou l'active
   (`a2enconf`, `apachectl configtest`, rechargement). Vérifier qu'une requête
   sur le catalogue et une sur card-api y laissent chacune leur ligne, et que
   l'adresse relevée est celle du client et non celle d'un relais
   (question 5).
3. **L'outil de comptage**, d'abord sur un journal synthétique versionné dans
   ses tests, sans aucune IP réelle. Chaque règle COUNTER a son test, et la
   liste des robots le sien, qui vérifie que curl, Python, wget, GDAL et R
   sont comptés. Puis une semaine du vrai journal, à la main, avant tout
   timer.
4. **La redirection du lac**, dans catalog-riverly-data-lake. Lou la pose
   avant tout changement de safran-fairy : le contrôle du catalogue refusera
   de publier des liens qui ne répondent pas, ce qui protège l'ordre.
5. **safran-fairy en 1.1.0** : liens par le lac, contrôle qui suit les
   redirections (`requests.head` ne les suit pas, `safran_fairy/check.py`),
   README, déclaration. Chaîne sans publication, puis Lou met à jour et suit
   le run de nuit.
6. **La tâche de nuit** du comptage, et le premier relevé une semaine plus
   tard.
7. **La sonde**, là où Lou l'a décidé (question 4).
8. **Plus tard, sur décision** : publier les comptes (question 6), GoAccess,
   le lien stable par variable (question 8), un rapport d'usage à DataCite
   sous le DOI de la fiche, la déclaration de MAKAHO-next.

## Questions pour Lou

À reposer telles quelles en reprenant ce plan. Chacune porte une
recommandation, sauf la première, qui se discute.

1. **La forme de ce qui compte, et où elle vit.** C'est la réserve de Lou :
   l'outil commun à part ne le convainc pas encore. Les formes à confronter,
   sans en avoir tranché aucune :
   - un outil commun, dans un dépôt neuf, comme le propose ce plan
   - une bibliothèque partagée plutôt qu'un outil : chaque service compte
     ses propres lignes du journal commun, dans sa tâche à lui, avec les
     mêmes règles
   - commencer dans safran-fairy seul, dans son run de nuit, et n'en
     extraire une pièce commune que le jour où un second service en a
     besoin
   - le loger dans card-api ou dans le dépôt du catalogue, ce qui lierait
     des services qui n'ont rien à voir
   Ce qui ne bouge pas d'une forme à l'autre : le journal commun d'Apache,
   les règles COUNTER, une déclaration par service.
2. **Les durées de conservation.** Le journal brut d'Apache, IP en clair :
   les 14 jours d'Ubuntu suffisent, puisque les comptes en sont tirés chaque
   nuit. Les comptes, anonymes : sans limite. À valider avec le délégué à la
   protection des données d'INRAE, la CNIL donnant 25 mois pour les données
   de mesure d'audience.
3. **Des utilisateurs distincts sur un mois ou un an.** COUNTER ne compte les
   uniques que par session d'une heure. Les compter sur un mois demande de
   garder un pseudonyme stable, un hachage salé comme celui du journal de
   card-api. Recommandé : s'en tenir à COUNTER dans l'outil commun, qui ne
   garde alors rien de personnel, et laisser card-api juger pour son journal.
4. **Où tourne la sonde.** Un poste allumé chaque jour (cron), une autre VM,
   une tâche planifiée GitHub (gratuite, mais arrêtée après 60 jours sans
   activité du dépôt), ou un service tiers du genre healthchecks.io.
   Recommandé : une autre machine d'INRAE s'il en existe une, sinon GitHub,
   dans un dépôt actif.
5. **Un relais devant la VM.** Si un proxy ou un répartiteur d'INRAE précède
   l'Apache de la VM, `%a` donne son adresse et non celle du client, et il
   faut `mod_remoteip`. À vérifier dans `stac-browser-access.log` : des
   adresses variées, ou toujours la même.
6. **Publier les comptes**, en CSV à côté du catalogue ou dans le README.
   Recommandé : après un mois de comptes vérifiés.
7. **L'adresse des téléchargements.** `catalog.riverly-data-lake.inrae.fr/data/…`,
   sans rien créer (recommandé), ou un domaine `data.…` à part, qui demande un
   enregistrement DNS et un certificat.
8. **Le lien stable par variable** (`…/data/safran-fairy/T`, toujours le
   fichier du jour), qui supprimerait le 404 du lendemain. Il demande que le
   run de nuit écrive une table qu'Apache lit. Recommandé : plus tard, à part.

## Pièges relevés

- Un vhost HTTPS créé par certbot est une copie : retoucher le vhost du
  port 80 ne le change pas. `GlobalLog` évite de toucher à l'un comme à
  l'autre.
- Une redirection est journalisée en 302, et les octets partent du S3. Pour
  une règle de redirection, c'est le 302 qui compte comme téléchargement, à
  la place du 200 de COUNTER : à écrire dans l'outil.
- `curl -O` ne suit pas une redirection, `curl -LO` si. `requests.get` la
  suit, `requests.head` non.
- STAC Browser est une application d'une seule page : sa navigation interne
  n'atteint pas le serveur, seules les arrivées directes sont des
  consultations visibles.
- Une lecture à distance (xarray, GDAL) fait une requête par plage d'octets
  sur la même adresse. La règle des 30 secondes et la session d'une heure en
  fondent l'essentiel. Si GDAL rappelle la redirection à chaque plage ou
  garde l'adresse finale : à mesurer le jour venu.

## Où reprendre

Rien n'est fait. Commencer par la réserve de Lou et la question 1, puis
l'étape 2, la capture, qui vaut pour toutes les formes, ne change rien de
ce qui est publié, et donne tout de suite la matière à compter.

## Sources

Lues le 3 décembre 2026.

- Code de pratique COUNTER pour les données de recherche, section 10 :
  <https://coprd.countermetrics.org/en/1.0.1/10-processing.html>
- Liste COUNTER-Robots : <https://github.com/atmire/COUNTER-Robots>
- Counter Processor, archivé : <https://github.com/CDLUC3/counter-processor>
- Apache, `GlobalLog` :
  <https://httpd.apache.org/docs/2.4/mod/mod_log_config.html#globallog>
- StorageGRID 11.9, sources de la documentation :
  <https://github.com/NetAppDocs/storagegrid-119>
- CNIL, mesure d'audience :
  <https://www.cnil.fr/fr/cookies-solutions-pour-les-outils-de-mesure-daudience>
- GitHub Actions, désactivation des tâches planifiées :
  <https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows>
- GoAccess, reprise des totaux : <https://github.com/allinurl/goaccess/issues/2667>
- Gatus et Uptime Kuma comparés : <https://www.bitdoze.com/uptime-kuma-vs-gatus/>
