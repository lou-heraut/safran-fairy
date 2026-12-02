# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the pipeline does on the bucket, against a bucket held in memory.

Every function receives its S3 client, so a stand-in that answers the few calls
the package makes is enough. Nothing here goes on the network.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib
import io
import json
import types
from pathlib import Path

import pandas as pd

from safran_fairy.bucket import to_upload, upload_s3
from safran_fairy.catalog import generate_stac_catalog
from safran_fairy.check import check_catalog
from safran_fairy.clean import clean_s3

ENDPOINT = "https://s3.example.org"
PREFIX = "data/safran-fairy"


class FakeS3:
    """The calls of a boto3 S3 client that the package uses, in memory."""

    def __init__(self, objects: dict, root: dict | None = None):
        self.objects = dict(objects)                     # key -> size
        self.root = root
        self.deleted = []
        self.meta = types.SimpleNamespace(endpoint_url=ENDPOINT)

    def get_paginator(self, name):
        objects = self.objects

        class Paginator:
            def paginate(self, Bucket, Prefix=""):
                stamp = dt.datetime(2026, 12, 1, 3, tzinfo=dt.timezone.utc)
                yield {"Contents": [{"Key": k, "Size": s, "LastModified": stamp}
                                    for k, s in sorted(objects.items())
                                    if k.startswith(Prefix)]}
        return Paginator()

    def get_object(self, Bucket, Key):
        if Key != "stac-data/catalog.json" or self.root is None:
            raise KeyError(Key)
        return {"Body": io.BytesIO(json.dumps(self.root).encode())}

    def upload_file(self, filename, Bucket, Key, ExtraArgs=None):
        self.objects[Key] = Path(filename).stat().st_size

    def delete_object(self, Bucket, Key):
        self.deleted.append(Key)
        del self.objects[Key]


def output(folder: Path, variable: str, last_day: str = "20261130") -> Path:
    path = folder / f"{variable}_QUOT_SIM2_19580801-{last_day}.nc"
    path.write_bytes(variable.encode())
    return path


def test_only_what_the_bucket_lacks_is_sent(tmp_path):
    same, resized, absent = (output(tmp_path, v) for v in ("T", "PE", "Q"))
    s3 = FakeS3({f"{PREFIX}/{same.name}": same.stat().st_size,
                 f"{PREFIX}/{resized.name}": resized.stat().st_size + 1})

    to_send, unchanged = to_upload(s3, "bucket", PREFIX, [same, resized, absent])

    assert (to_send, unchanged) == ([resized, absent], [same])
    assert upload_s3(s3, "bucket", PREFIX, to_send) == []
    assert f"{PREFIX}/{absent.name}" in s3.objects


def test_the_purge_keeps_the_newest_coverage_of_each_naming():
    newest = f"{PREFIX}/T_QUOT_SIM2_19580801-20261130.nc"
    superseded = f"{PREFIX}/T_QUOT_SIM2_19580801-20261031.nc"
    s3 = FakeS3({newest: 1, superseded: 1,
                 # alone in the legacy naming, judged apart from the target one
                 f"{PREFIX}/T_QUOT_SIM2_historical-19580801-20201231.nc": 1,
                 f"{PREFIX}/PE_QUOT_SIM2_19580801-20261031.nc": 1,
                 # another folder, which only shares the beginning of the prefix
                 f"{PREFIX}-test/T_QUOT_SIM2_19580801-20260930.nc": 1})

    assert clean_s3(s3, "bucket", PREFIX) == [superseded]
    assert s3.deleted == [superseded]


def test_the_catalogue_describes_the_newest_file_of_each_variable(
        tmp_path, variables_file, grid_file, monkeypatch):
    # The package exports a function named check, which hides the module
    check_module = importlib.import_module("safran_fairy.check")
    monkeypatch.setattr(check_module, "_stac_schema", lambda path: ([], []))

    out = tmp_path / "out"
    out.mkdir()
    variables = list(pd.read_csv(variables_file)["variable"])
    online = {f"{PREFIX}/{p.name}": p.stat().st_size
              for p in (output(out, v) for v in variables)}
    online[f"{PREFIX}/T_QUOT_SIM2_19580801-20261031.nc"] = 1          # older
    online[f"{PREFIX}-test/T_QUOT_SIM2_19580801-20261231.nc"] = 1     # elsewhere
    # The local copy of this one no longer matches what is online
    changed = variables[0]
    online[f"{PREFIX}/{changed}_QUOT_SIM2_19580801-20261130.nc"] += 1
    foreign = {"rel": "child", "href": f"{ENDPOINT}/bucket/stac-data/other/collection.json"}

    files = generate_stac_catalog(FakeS3(online, root={"links": [foreign]}), "bucket",
                                  PREFIX, catalog_dir=tmp_path / "cat", output_dir=out,
                                  variables_file=variables_file, grid_file=grid_file)

    items = tmp_path / "cat" / "safran-fairy" / "items"
    item = json.loads((items / "T_SIM2.json").read_text())
    asset = item["assets"]["data"]
    assert asset["href"] == f"{ENDPOINT}/bucket/{PREFIX}/T_QUOT_SIM2_19580801-20261130.nc"
    assert asset["file:checksum"] == "1220" + hashlib.sha256(b"T").hexdigest()
    assert item["properties"]["end_datetime"] == "2026-11-30T00:00:00Z"
    root = json.loads((tmp_path / "cat" / "catalog.json").read_text())
    assert foreign in root["links"]
    # Everything passes but the item whose local copy differs: it has no checksum
    assert check_catalog(files, variables_file, grid_file,
                         check_assets=False) == [items / f"{changed}_SIM2.json"]
