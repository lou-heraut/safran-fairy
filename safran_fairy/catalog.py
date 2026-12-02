# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the STAC catalogue describing what is published on the bucket.

The catalogue is generated from the bucket itself, never from the local output
folder: what it describes is what is actually online.

One collection holding one item per variable. The per variable sub collections
of the previous version served no purpose once a variable maps to a single file.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import boto3
import pandas as pd
from pyproj import Transformer

from .report import banner, line, phase, summary

from .convert import regular_axes
from .tools import parse_filename


STAC_VERSION = "1.1.0"
EXTENSIONS = [
    "https://stac-extensions.github.io/datacube/v2.2.0/schema.json",
    "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
    "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
    "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
]

EPSG = 27572
STEP = 8000

DOI = "10.57745/BAZ12C"
CITATION = ("Météo-France, Données changement climatique SIM quotidienne "
            "(SAFRAN-ISBA-MODCOU), diffusées sur data.gouv.fr, "
            "https://doi.org/10.57745/BAZ12C")
LICENCE_URL = "https://www.etalab.gouv.fr/licence-ouverte-open-licence"
SOURCE_URL = "https://www.data.gouv.fr/datasets/6569b27598256cc583c917a7"

PROVIDERS = [
    {"name": "Météo-France / CNRM", "roles": ["producer", "licensor"],
     "url": "https://www.meteofrance.fr"},
    {"name": "INRAE, UR RiverLy", "roles": ["processor", "host"],
     "url": "https://www.riverly.inrae.fr/"},
]


def safe_str(value) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value)


def fmt_date(yyyymmdd: str) -> str:
    return f"{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}T00:00:00Z"


def multihash_sha256(path: Path) -> str:
    """
    Empreinte au format multihash attendu par l'extension « file ».

    Le préfixe « 1220 » se lit 0x12 pour sha2-256 et 0x20 pour 32 octets : la
    chaîne dit d'elle-même quel algorithme la produit, de sorte que celui qui
    vérifie n'a pas à le deviner.
    """
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return "1220" + digest.hexdigest()


def cube_dimensions(x, y, first_day: str, last_day: str) -> dict:
    """Forme et étendue du cube, pour qui n'a pas téléchargé le fichier."""
    return {
        "time": {"type": "temporal",
                 "extent": [fmt_date(first_day), fmt_date(last_day)],
                 "step": "P1D"},
        "y": {"type": "spatial", "axis": "y", "unit": "m",
              "extent": [float(y[0]), float(y[-1])], "step": STEP,
              "reference_system": EPSG},
        "x": {"type": "spatial", "axis": "x", "unit": "m",
              "extent": [float(x[0]), float(x[-1])], "step": STEP,
              "reference_system": EPSG},
    }


def bbox_wgs84(x, y, step: int = STEP) -> list[float]:
    """
    L'emprise du raster en WGS 84, calculée sur la grille de référence.

    La valeur était figée dans le code, et c'était celle de la France
    continentale : elle s'arrêtait à 8,18 est et 42,35 nord, laissant dehors
    toute la Corse, dont le point le plus au sud est à 41,34 nord et 9,15 est,
    et l'est du domaine alpin, qui va jusqu'à 10,04 est. Le même piège que
    « SIM2.shp », qui n'a que 8 813 des 9 892 points, Corse absente.

    Les bornes portent sur les bords de maille et non sur les centres, une
    demi-maille plus loin de chaque côté, l'emprise décrivant le raster publié.
    Le contour est densifié parce que la projection conique courbe les bords :
    les quatre coins seuls placent le nord 0,24 degré trop bas.
    """
    half = step / 2
    x0, x1 = float(min(x)) - half, float(max(x)) + half
    y0, y1 = float(min(y)) - half, float(max(y)) + half

    n = 400
    outline = ([(x0 + (x1 - x0) * i / (n - 1), y_edge) for i in range(n)
                for y_edge in (y0, y1)]
               + [(x_edge, y0 + (y1 - y0) * i / (n - 1)) for i in range(n)
                  for x_edge in (x0, x1)])
    lon, lat = Transformer.from_crs(EPSG, 4326, always_xy=True).transform(
        [p[0] for p in outline], [p[1] for p in outline])
    return [min(lon), min(lat), max(lon), max(lat)]


def build_item(variable, remote, meta, x, y, collection_id, urls) -> dict:
    """Un item, décrivant un fichier NetCDF publié."""
    item_id = (f"{variable}_SIM2_{remote['version']}" if remote["version"]
               else f"{variable}_SIM2")
    bbox = bbox_wgs84(x, y)
    description = safe_str(meta.get("description")) or variable
    updated = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"

    asset = {
        "href": remote["url"],
        "type": "application/netcdf",
        "title": remote["filename"],
        "roles": ["data"],
        "file:size": remote["size"],
    }
    if remote.get("checksum"):
        asset["file:checksum"] = remote["checksum"]

    return {
        "type": "Feature",
        "stac_version": STAC_VERSION,
        "stac_extensions": EXTENSIONS,
        "id": item_id,
        "collection": collection_id,
        "geometry": {"type": "Polygon", "coordinates": [[
            [bbox[0], bbox[1]], [bbox[2], bbox[1]], [bbox[2], bbox[3]],
            [bbox[0], bbox[3]], [bbox[0], bbox[1]]]]},
        "bbox": bbox,
        "properties": {
            "datetime": None,
            "start_datetime": fmt_date(remote["first_day"]),
            "end_datetime": fmt_date(remote["last_day"]),
            "created": remote["created"],
            "updated": updated,
            "title": f"SIM2 {variable} : {description}",
            "description": description,
            "license": "other",
            "providers": PROVIDERS,
            "sci:doi": DOI,
            "sci:citation": CITATION,
            "processing:software": {"safran-fairy": "en développement"},
            "processing:datetime": remote["created"],
            "processing:lineage": (
                "Transposition sans altération des CSV quotidiens SIM2 publiés "
                "par Météo-France sur data.gouv.fr : un NetCDF par variable, "
                "grille Lambert II étendu inchangée."),
            "proj:code": f"EPSG:{EPSG}",
            "proj:shape": [len(y), len(x)],
            "proj:bbox": [float(x[0]) - STEP / 2, float(y[0]) - STEP / 2,
                          float(x[-1]) + STEP / 2, float(y[-1]) + STEP / 2],
            "cube:dimensions": cube_dimensions(x, y, remote["first_day"],
                                               remote["last_day"]),
            "cube:variables": {
                variable: {"dimensions": ["time", "y", "x"], "type": "data",
                           "description": description,
                           "unit": safe_str(meta.get("unite_cf"))}},
        },
        "assets": {"data": asset},
        "links": [
            {"rel": "root", "href": urls["catalog"], "type": "application/json"},
            {"rel": "parent", "href": urls["collection"], "type": "application/json"},
            {"rel": "collection", "href": urls["collection"], "type": "application/json"},
            {"rel": "self", "href": f"{urls['base']}/items/{item_id}.json",
             "type": "application/json"},
            {"rel": "cite-as", "href": f"https://doi.org/{DOI}"},
            {"rel": "license", "href": LICENCE_URL, "title": "Licence Ouverte 2.0 (Etalab)"},
            {"rel": "via", "href": SOURCE_URL, "title": "Jeu de données source"},
        ],
    }


def build_collection(items, variables_meta, collection_id, urls, interval,
                     bbox) -> dict:
    """La collection, qui résume ce que ses items contiennent."""
    return {
        "type": "Collection",
        "stac_version": STAC_VERSION,
        "stac_extensions": [EXTENSIONS[2]],
        "id": collection_id,
        "title": ("SIM2 : réanalyse hydrométéorologique quotidienne "
                  "SAFRAN-ISBA-MODCOU"),
        "description": (
            "Données quotidiennes de réanalyse atmosphérique et de bilan "
            "hydrique sur la France métropolitaine, sur une grille de 8 km, "
            "depuis le 1er août 1958. Composante de surface de la chaîne "
            "hydrométéorologique SIM développée par Météo-France et le CNRM. "
            "Ce dépôt transpose les CSV quotidiens publiés sur data.gouv.fr en "
            "un fichier NetCDF par variable, sans altérer les valeurs."),
        "license": "other",
        "extent": {
            "spatial": {"bbox": [bbox]},
            "temporal": {"interval": [list(interval)]},
        },
        "keywords": ["SAFRAN", "SIM2", "ISBA", "MODCOU", "réanalyse",
                     "hydrométéorologie", "France", "Météo-France"],
        "providers": PROVIDERS,
        "sci:doi": DOI,
        "sci:citation": CITATION,
        "summaries": {
            "variable": sorted({v for i in items
                                for v in i["properties"]["cube:variables"]}),
            "proj:code": [f"EPSG:{EPSG}"],
        },
        "item_assets": {
            "data": {"type": "application/netcdf", "roles": ["data"],
                     "title": "Chronique complète de la variable, au format NetCDF"}},
        "links": [
            {"rel": "root", "href": urls["catalog"], "type": "application/json"},
            {"rel": "parent", "href": urls["catalog"], "type": "application/json"},
            {"rel": "self", "href": urls["collection"], "type": "application/json"},
            {"rel": "cite-as", "href": f"https://doi.org/{DOI}"},
            {"rel": "license", "href": LICENCE_URL, "title": "Licence Ouverte 2.0 (Etalab)"},
            {"rel": "via", "href": SOURCE_URL, "title": "Jeu de données source"},
            *[{"rel": "item", "href": f"{urls['base']}/items/{i['id']}.json",
               "type": "application/json", "title": i["properties"]["title"]}
              for i in items],
        ],
    }


def build_root_catalog(catalog_id, urls, collection_title, existing=None) -> dict:
    """
    Le catalogue racine du bucket, point d'entrée de tout le reste.

    Les liens « child » qui ne sont pas les nôtres sont conservés tels quels :
    le bucket n'héberge aujourd'hui que ce jeu, mais s'il en accueillait un
    autre, le regénérer d'ici ne doit pas l'effacer.
    """
    others = [l for l in (existing or {}).get("links", [])
              if l.get("rel") == "child" and l.get("href") != urls["collection"]]
    return {
        "type": "Catalog",
        "stac_version": STAC_VERSION,
        "id": catalog_id,
        "title": "RiverLy Data Lake",
        "description": (
            "Catalogue des jeux de données hydrologiques et climatiques mis à "
            "disposition par l'unité de recherche RiverLy d'INRAE."),
        "links": [
            {"rel": "root", "href": urls["catalog"], "type": "application/json"},
            {"rel": "self", "href": urls["catalog"], "type": "application/json"},
            {"rel": "child", "href": urls["collection"],
             "type": "application/json", "title": collection_title},
            *others,
        ],
    }


def read_root_catalog(s3, S3_BUCKET):
    """Le catalogue racine en ligne, ou None s'il n'existe pas encore."""
    try:
        return json.loads(
            s3.get_object(Bucket=S3_BUCKET, Key="stac-data/catalog.json")["Body"].read())
    except Exception:
        return None


def generate_stac_catalog(CATALOG_DIR,
                          S3_BUCKET: str,
                          S3_PREFIX: str = "",
                          METADATA_VARIABLES_FILE: str = None,
                          METADATA_GRID_FILE: str = None,
                          OUTPUT_DIR: str = None,
                          S3_ACCESS_KEY: str = None,
                          S3_SECRET_KEY: str = None,
                          S3_ENDPOINT: str = None,
                          S3_REGION: str = None) -> list:
    """
    Génère le catalogue STAC décrivant ce qui est publié sur le bucket.

    Args:
        CATALOG_DIR (str | Path):      dossier de sortie du catalogue.
        S3_PREFIX (str):               préfixe des données sur le bucket.
        METADATA_VARIABLES_FILE (str): table des variables.
        METADATA_GRID_FILE (str):      grille de référence, pour les dimensions du cube.
        OUTPUT_DIR (str, optional):    dossier des sorties locales. Quand un fichier
                                       du bucket s'y retrouve à l'identique, son
                                       empreinte est calculée et publiée.

    Returns:
        list[Path]: les fichiers JSON écrits.
    """
    banner("catalog")
    phase("CATALOGUE STAC")

    base_url = f"{S3_ENDPOINT.rstrip('/')}/{S3_BUCKET}"
    dataset = S3_PREFIX.strip("/").split("/")[-1] if S3_PREFIX else "dataset"
    urls = {"base": f"{base_url}/stac-data/{dataset}",
            "catalog": f"{base_url}/stac-data/catalog.json",
            "collection": f"{base_url}/stac-data/{dataset}/collection.json"}
    collection_id = f"sim2-{dataset}"

    s3 = boto3.client("s3", aws_access_key_id=S3_ACCESS_KEY,
                      aws_secret_access_key=S3_SECRET_KEY,
                      endpoint_url=S3_ENDPOINT, region_name=S3_REGION)

    # Le plus récent par (variable, version) : les deux nommages coexistent
    # tant que les fichiers hérités n'ont pas été retirés du bucket.
    newest = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=S3_BUCKET,
                                                             Prefix=S3_PREFIX):
        for obj in page.get("Contents", []):
            name = Path(obj["Key"]).name
            parsed = parse_filename(name)
            if not parsed:
                continue
            key = (parsed["variable"], parsed["version"])
            if key in newest and newest[key]["last_day"] >= parsed["last_day"]:
                continue
            newest[key] = {**parsed, "filename": name,
                           "url": f"{base_url}/{obj['Key']}",
                           "size": obj["Size"],
                           "created": f"{obj['LastModified']:%Y-%m-%dT%H:%M:%SZ}"}

    if not newest:
        line("⚠️  aucun fichier reconnu sur le bucket")
        return []

    # Empreinte calculée sur la copie locale, quand elle correspond à l'octet près.
    if OUTPUT_DIR:
        for remote in newest.values():
            local = Path(OUTPUT_DIR) / remote["filename"]
            if local.exists() and local.stat().st_size == remote["size"]:
                remote["checksum"] = multihash_sha256(local)

    var_meta = {}
    if METADATA_VARIABLES_FILE and Path(METADATA_VARIABLES_FILE).exists():
        var_meta = pd.read_csv(METADATA_VARIABLES_FILE,
                               index_col="variable").to_dict(orient="index")
    x, y = regular_axes(METADATA_GRID_FILE)

    # Le tri porte sur une clé qui accepte les deux nommages : « version » vaut
    # None sur le nommage cible, et sorted() sur les couples bruts compare alors
    # None à « historical » dès que la même variable est présente sous les deux
    # formes, ce qui est le cas tant que le bucket n'a pas été purgé.
    ordered = sorted(newest.items(), key=lambda kv: (kv[0][0], kv[0][1] or ""))
    items = [build_item(variable, remote, var_meta.get(variable, {}),
                        x, y, collection_id, urls)
             for (variable, _), remote in ordered]
    interval = (min(i["properties"]["start_datetime"] for i in items),
                max(i["properties"]["end_datetime"] for i in items))
    collection = build_collection(items, var_meta, collection_id, urls, interval,
                                  bbox_wgs84(x, y))

    root = build_root_catalog(S3_BUCKET, urls, collection["title"],
                              read_root_catalog(s3, S3_BUCKET))

    # L'arborescence locale reproduit celle du bucket, de sorte que la
    # publication soit une recopie et que ce qui traîne se repère au même
    # endroit des deux côtés.
    catalog_dir = Path(CATALOG_DIR)
    items_dir = catalog_dir / dataset / "items"
    items_dir.mkdir(parents=True, exist_ok=True)
    for old in catalog_dir.rglob("*.json"):
        old.unlink()

    written = []
    for document, path in ([(root, catalog_dir / "catalog.json"),
                            (collection, catalog_dir / dataset / "collection.json")]
                           + [(i, items_dir / f"{i['id']}.json") for i in items]):
        path.write_text(json.dumps(document, ensure_ascii=False, indent=2))
        written.append(path)

    with_checksum = sum(1 for f in newest.values() if f.get("checksum"))
    summary({"version": STAC_VERSION, "items": len(items), "empreintes": with_checksum})
    return written
