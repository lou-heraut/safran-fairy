# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""When a source is fetched again, and what the local mirror keeps."""

from __future__ import annotations

from safran_fairy.download import has_changed, remove_orphans
from safran_fairy.sources import Resource

SIZE = 1000


def year_resource(last_modified: str = "2026-11-30T10:00:00") -> Resource:
    return Resource(id="r1958", filename="QUOT_SIM2_1958.csv.gz",
                    url="https://x/QUOT_SIM2_1958.csv.gz",
                    last_modified=last_modified, size=SIZE, kind="year", year=1958)


def state_of(r: Resource) -> dict:
    return {r.id: {"filename": r.filename, "last_modified": r.last_modified,
                   "size_bytes": r.size}}


def test_an_intact_copy_matching_the_state_is_kept(tmp_path):
    r = year_resource()
    (tmp_path / r.filename).write_bytes(b"x" * SIZE)
    assert not has_changed(r, state_of(r), tmp_path)


def test_every_reason_to_fetch_again(tmp_path):
    r = year_resource()
    path = tmp_path / r.filename

    assert has_changed(r, {}, tmp_path), "never downloaded"

    path.write_bytes(b"x" * SIZE)
    revised = year_resource(last_modified="2026-12-01T10:00:00")
    assert has_changed(revised, state_of(r), tmp_path), "revised upstream"

    path.write_bytes(b"x" * (SIZE // 2))
    assert has_changed(r, state_of(r), tmp_path), "truncated locally"

    path.unlink()
    assert has_changed(r, state_of(r), tmp_path), "deleted locally"


def test_the_mirror_drops_what_upstream_no_longer_serves(tmp_path, capsys):
    r = year_resource()
    kept = tmp_path / r.filename
    orphan = tmp_path / "QUOT_SIM2_1950-1959.csv.gz"
    kept.write_bytes(b"x")
    orphan.write_bytes(b"x")

    removed = remove_orphans([r], tmp_path)

    assert removed == [orphan]
    assert kept.exists() and not orphan.exists()
    assert remove_orphans([r], tmp_path) == []
