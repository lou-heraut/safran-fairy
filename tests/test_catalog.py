# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""The STAC catalogue as it is generated, and the check that guards its upload.

The catalogue is built here from the reference sheets, without the bucket. The
schema validation is left out: it fetches the schemas online, and it runs anyway
before every publication.
"""

from __future__ import annotations

import importlib
import json

import pandas as pd
import pytest

import safran_fairy
from safran_fairy.catalog import (bbox_wgs84, build_collection, build_item,
                                  build_root_catalog)
from safran_fairy.check import check_catalog
from safran_fairy.convert import read_grid, regular_axes

BASE = "https://s3.example.org/bucket"
URLS = {"base": f"{BASE}/stac-data/safran-fairy",
        "catalog": f"{BASE}/stac-data/catalog.json",
        "collection": f"{BASE}/stac-data/safran-fairy/collection.json"}
# The value once frozen in the code: continental France, Corsica left out
CONTINENTAL_BBOX = [-5.2, 42.3, 8.2, 51.1]


def published(variable: str) -> dict:
    """What the catalogue reads of one file on the bucket."""
    name = f"{variable}_QUOT_SIM2_19580801-20261130.nc"
    return {"version": None, "filename": name, "url": f"{BASE}/data/{name}",
            "size": 100, "created": "2026-12-01T03:00:00Z",
            "first_day": "19580801", "last_day": "20261130",
            "checksum": "1220" + "0" * 64}


@pytest.fixture
def catalogue(tmp_path, variables_file, grid_file, monkeypatch) -> dict:
    """A full catalogue written to disk, as generate_stac_catalog lays it out."""
    # The package exports a function named check, which hides the module
    check_module = importlib.import_module("safran_fairy.check")
    monkeypatch.setattr(check_module, "_stac_schema", lambda path: ([], []))

    meta = pd.read_csv(variables_file, index_col="variable").to_dict(orient="index")
    x, y = regular_axes(grid_file)
    items = [build_item(v, published(v), meta[v], x, y, "sim2-safran-fairy", URLS)
             for v in sorted(meta)]
    collection = build_collection(items, "sim2-safran-fairy", URLS,
                                  ("1958-08-01T00:00:00Z", "2026-11-30T00:00:00Z"),
                                  bbox_wgs84(x, y))
    root = build_root_catalog("bucket", URLS, collection["title"])

    items_dir = tmp_path / "safran-fairy" / "items"
    items_dir.mkdir(parents=True)
    paths = {"catalog.json": tmp_path / "catalog.json",
             "collection.json": tmp_path / "safran-fairy" / "collection.json"}
    paths.update({f"items/{i['id']}.json": items_dir / f"{i['id']}.json" for i in items})
    for document, path in zip([root, collection, *items], paths.values()):
        path.write_text(json.dumps(document, ensure_ascii=False))
    return paths


def run_check(catalogue, variables_file, grid_file):
    return check_catalog(list(catalogue.values()), variables_file, grid_file,
                         check_assets=False)


def test_the_extent_covers_every_grid_point_corsica_included(grid_file):
    grid = read_grid(grid_file)
    west, south, east, north = bbox_wgs84(*regular_axes(grid_file))
    assert west <= grid["lon"].min() and east >= grid["lon"].max()
    assert south <= grid["lat"].min() and north >= grid["lat"].max()
    assert south < CONTINENTAL_BBOX[1] and east > CONTINENTAL_BBOX[2]


def test_a_generated_catalogue_passes(catalogue, variables_file, grid_file):
    assert len(catalogue) == 2 + len(pd.read_csv(variables_file))
    assert run_check(catalogue, variables_file, grid_file) == []



def test_items_name_the_version_of_the_code(catalogue):
    item = json.loads(catalogue["items/T_SIM2.json"].read_text())
    assert (item["properties"]["processing:software"]
            == {"safran-fairy": safran_fairy.__version__})


DEFECTS = {
    "asset without checksum": (
        "items/T_SIM2.json", lambda d: d["assets"]["data"].pop("file:checksum")),
    "extent of continental France": (
        "items/T_SIM2.json", lambda d: d.update(bbox=CONTINENTAL_BBOX)),
    "undeclared variable": (
        "items/T_SIM2.json", lambda d: d.update(id="ET0_HARGREAVES_SIM2")),
    "reversed dates": (
        "items/T_SIM2.json", lambda d: d["properties"].update(
            start_datetime="2026-11-30T00:00:00Z", end_datetime="1958-08-01T00:00:00Z")),
    "item without collection": (
        "items/T_SIM2.json", lambda d: d.pop("collection")),
    "missing item": (
        "collection.json", lambda d: d["links"].remove(
            next(l for l in d["links"] if l["rel"] == "item"))),
    "data declared under the GPL": (
        "collection.json", lambda d: next(
            l for l in d["links"] if l["rel"] == "license").update(
                href="https://www.gnu.org/licenses/gpl-3.0.html", title="GPL-3.0")),
    "root without child": (
        "catalog.json", lambda d: d.update(
            links=[l for l in d["links"] if l["rel"] != "child"])),
}


@pytest.mark.parametrize("defect", DEFECTS)
def test_each_defect_is_refused(defect, catalogue, variables_file, grid_file):
    target, damage = DEFECTS[defect]
    document = json.loads(catalogue[target].read_text())
    damage(document)
    catalogue[target].write_text(json.dumps(document, ensure_ascii=False))

    assert run_check(catalogue, variables_file, grid_file) == [catalogue[target]]


def test_the_root_keeps_children_it_did_not_create():
    foreign = {"rel": "child", "href": f"{BASE}/stac-data/other/collection.json"}
    ours = {"rel": "child", "href": URLS["collection"]}
    root = build_root_catalog("bucket", URLS, "SIM2",
                              existing={"links": [foreign, ours]})
    children = [l["href"] for l in root["links"] if l["rel"] == "child"]
    assert children == [URLS["collection"], foreign["href"]]
