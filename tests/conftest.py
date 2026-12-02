# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared fixtures.

Most tests build small synthetic files and run in a few seconds. Those marked
« integration » replay the chain on three real years of the source archive and
are skipped when those files are not on the disk.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import xarray as xr

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_CONFIG = ROOT / "config.json.dist"
RESOURCES = ROOT / "resources"
INTEGRATION_YEARS = ("1958", "1959", "1960")


@pytest.fixture(scope="session")
def template_config() -> dict:
    return json.loads(TEMPLATE_CONFIG.read_text())


@pytest.fixture(scope="session")
def variables_file(template_config) -> Path:
    return RESOURCES / template_config["METADATA_VARIABLES_FILE"]


@pytest.fixture(scope="session")
def grid_file(template_config) -> Path:
    return RESOURCES / template_config["METADATA_GRID_FILE"]


@pytest.fixture(scope="session")
def source_dir(template_config) -> Path:
    """The local mirror of the upstream archive, as the dev config names it."""
    config_file = ROOT / "config.json"
    config = json.loads(config_file.read_text()) if config_file.exists() else template_config
    return ROOT / config["DOWNLOAD_DIR"]


@pytest.fixture
def real_workspace(tmp_path, source_dir) -> Path:
    """A scratch copy of three real source years, for the integration tests."""
    missing = [y for y in INTEGRATION_YEARS
               if not (source_dir / f"QUOT_SIM2_{y}.csv.gz").exists()]
    if missing:
        pytest.skip(f"source years not on disk: {', '.join(missing)}")
    for name in ("dl", "raw", "split", "conv", "out"):
        (tmp_path / name).mkdir()
    for year in INTEGRATION_YEARS:
        shutil.copy(source_dir / f"QUOT_SIM2_{year}.csv.gz", tmp_path / "dl")
    return tmp_path


def sound_dataset(variable: str = "T", days: int = 5,
                  first_day: str = "1958-08-01") -> xr.Dataset:
    """
    A dataset shaped like a published file: full grid, 9 892 filled cells per
    time step, float32 variable with its metadata, and a crs variable.
    """
    from safran_fairy.check import GRID_POINTS, GRID_SHAPE

    ny, nx = GRID_SHAPE
    values = np.full((days, ny, nx), np.nan, dtype=np.float32)
    values.reshape(days, -1)[:, :GRID_POINTS] = 1.0
    time = pd.date_range(first_day, periods=days, freq="D")
    ds = xr.Dataset(
        {variable: (("time", "y", "x"), values,
                    {"long_name": "Température", "units": "degC",
                     "grid_mapping": "crs", "cell_methods": "time: mean"}),
         "crs": ((), 0)},
        coords={"time": time,
                "y": 1_617_000 + 8000 * np.arange(ny),
                "x": 60_000 + 8000 * np.arange(nx)})
    return ds


def name_of(ds: xr.Dataset, variable: str = "T") -> str:
    """The file name that announces the real coverage of a dataset."""
    time = pd.DatetimeIndex(ds.time.values)
    return f"{variable}_QUOT_SIM2_{time.min():%Y%m%d}-{time.max():%Y%m%d}.nc"
