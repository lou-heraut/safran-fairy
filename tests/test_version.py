# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""The version number lives in safran_fairy/__init__.py; the rest follows it."""

from __future__ import annotations

import re

import pytest

import safran_fairy
from conftest import ROOT

VERSION = safran_fairy.__version__


def test_pyproject_reads_the_version_from_the_package():
    tomllib = pytest.importorskip("tomllib")  # Python 3.11 and later
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert "version" in pyproject["project"]["dynamic"]
    assert "version" not in pyproject["project"]
    assert (pyproject["tool"]["setuptools"]["dynamic"]["version"]["attr"]
            == "safran_fairy.__version__")


def test_citation_repeats_the_same_version_when_it_gives_one():
    found = re.search(r"^version:\s*['\"]?([^'\"\s]+)",
                      (ROOT / "CITATION.cff").read_text(), re.MULTILINE)
    if found:
        assert found.group(1) == VERSION


def test_a_released_version_has_its_changelog_section():
    if re.fullmatch(r"\d+\.\d+\.\d+", VERSION):
        assert f"## [{VERSION}]" in (ROOT / "CHANGELOG.md").read_text()
