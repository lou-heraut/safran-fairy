# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""The assembly rule: yearly files concatenated, then the rolling window only
for the days no yearly file covers yet."""

from __future__ import annotations

import os
import shutil

import netCDF4
import numpy as np
import pandas as pd
import pytest
import xarray as xr

import safran_fairy
from safran_fairy.build import NCRCAT, build, inventory

pytestmark = pytest.mark.skipif(shutil.which("ncrcat") is None,
                                reason="NCO is not installed")

ROLLING_VALUE = 9999.0


def write_piece(path, first_day: str, days: int, value: float) -> None:
    """A tiny file shaped like the converted cache, on a 2 x 3 grid."""
    time = pd.date_range(first_day, periods=days, freq="D")
    ds = xr.Dataset(
        {"T": (("time", "y", "x"), np.full((days, 2, 3), value, dtype=np.float32),
               {"long_name": "Température", "units": "degC",
                "grid_mapping": "crs", "cell_methods": "time: mean"})},
        coords={"time": time, "y": [0.0, 8000.0], "x": [0.0, 8000.0, 16000.0]})
    ds.to_netcdf(path, unlimited_dims=["time"],
                 encoding={"time": {"units": "days since 1970-01-01",
                                    "dtype": "float64"}})


@pytest.fixture
def cache(tmp_path):
    conv = tmp_path / "conv"
    conv.mkdir()
    write_piece(conv / "T_QUOT_SIM2_1958.nc", "1958-12-29", 3, 1958.0)
    write_piece(conv / "T_QUOT_SIM2_1959.nc", "1959-01-01", 3, 1959.0)
    return conv


def test_the_cache_is_sorted_by_variable(cache):
    write_piece(cache / "T_QUOT_SIM2_latest.nc", "1959-01-02", 5, ROLLING_VALUE)
    found = inventory(cache)
    assert sorted(found["T"]["years"]) == [1958, 1959]
    assert found["T"]["rolling"].name == "T_QUOT_SIM2_latest.nc"


def test_yearly_files_win_and_the_rolling_window_only_extends(cache, tmp_path):
    write_piece(cache / "T_QUOT_SIM2_latest.nc", "1959-01-02", 5, ROLLING_VALUE)

    [output] = build(cache, tmp_path / "out", variables=["T"])

    assert output.name == "T_QUOT_SIM2_19581229-19590106.nc"
    with xr.open_dataset(output) as ds:
        time = pd.DatetimeIndex(ds.time.values)
        values = ds["T"].isel(y=0, x=0).values
        cell_methods = ds["T"].attrs.get("cell_methods")
        time_attrs = dict(ds.time.attrs)
        history = ds.attrs["history"]
    assert time.is_unique and time.is_monotonic_increasing
    assert len(time) == 9
    # 1959-01-02 and 03 come from the yearly file, not from the overlap
    assert list(values) == [1958] * 3 + [1959] * 3 + [ROLLING_VALUE] * 3
    # NCO 5.0.6 appended "time: mean" here and put one on the time axis.
    # NCO 5.2.1 no longer does, hence the test on NCRCAT below.
    assert cell_methods == "time: mean"
    assert "cell_methods" not in time_attrs
    assert "fichiers annuels 1958 à 1959" in history
    # Whoever downloads the file has only the file: it names the code that made it
    assert f"safran-fairy {safran_fairy.__version__} " in history
    assert "fenêtre glissante" in history


def test_a_rolling_window_that_brings_nothing_is_left_out(cache, tmp_path):
    write_piece(cache / "T_QUOT_SIM2_latest.nc", "1959-01-01", 3, ROLLING_VALUE)

    [output] = build(cache, tmp_path / "out", variables=["T"])

    assert output.name == "T_QUOT_SIM2_19581229-19590103.nc"
    with netCDF4.Dataset(output) as ds:
        assert "fenêtre glissante" not in ds.getncattr("history")
    assert not list((tmp_path / "out").glob("*_tail.nc"))


def test_an_up_to_date_output_is_left_alone_until_an_input_changes(cache, tmp_path):
    out = tmp_path / "out"
    [first] = build(cache, out, variables=["T"])
    stamp = first.stat().st_mtime_ns

    [again] = build(cache, out, variables=["T"])
    assert again == first and again.stat().st_mtime_ns == stamp

    # A year revised upstream keeps its name and its end date: only its date
    # tells that it changed.
    later = first.stat().st_mtime + 10
    os.utime(cache / "T_QUOT_SIM2_1959.nc", (later, later))
    [rebuilt] = build(cache, out, variables=["T"])
    assert rebuilt.stat().st_mtime_ns != stamp


def test_leftovers_of_an_interrupted_assembly_are_swept(cache, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    leftovers = [out / "T_QUOT_SIM2_latest_tail.nc", out / "T_QUOT_SIM2_tmp.nc",
                 out / "T_QUOT_SIM2_tmp.nc.pid123.ncrcat.tmp"]
    for path in leftovers:
        path.write_bytes(b"")

    build(cache, out, variables=["T"])

    assert not any(p.exists() for p in leftovers)


def test_ncrcat_never_appends_and_never_annotates():
    """-A wrote a reversed attribute name, and --no_cll_mth is the only thing
    that stops NCO 5.0.6 from rewriting cell_methods."""
    assert "--no_cll_mth" in NCRCAT
    assert "-A" not in NCRCAT


def test_an_unknown_variable_is_refused(cache, tmp_path):
    with pytest.raises(RuntimeError, match="ETP"):
        build(cache, tmp_path / "out", variables=["ETP"])
