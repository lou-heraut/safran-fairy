# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""The blocking check before publication, on each defect it exists to catch."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from conftest import ROOT, name_of, sound_dataset
from safran_fairy.check import (_check_grid, _check_time, _check_variable,
                                check, check_file)
from safran_fairy.tools import parse_filename


def time_problems(ds: xr.Dataset) -> list[str]:
    return _check_time(ds, parse_filename(name_of(ds)))


def with_time(ds: xr.Dataset, dates) -> xr.Dataset:
    ds = ds.isel(time=[0] * len(dates))
    return ds.assign_coords(time=pd.DatetimeIndex(dates))


def test_a_sound_file_passes(tmp_path):
    ds = sound_dataset()
    path = tmp_path / name_of(ds)
    ds.to_netcdf(path)
    assert check_file(path) == []
    assert check([path]) == []


def test_the_record_written_twice_of_4_august_2026():
    """The defect that went online: the whole record twice, one break."""
    days = pd.date_range("1958-08-01", periods=4, freq="D")
    ds = with_time(sound_dataset(), list(days) + list(days))
    problems = time_problems(ds)
    assert any("en double" in p for p in problems)
    assert any("non monotone" in p for p in problems)


def test_a_gap_a_late_start_and_a_lying_name():
    ds = with_time(sound_dataset(), ["1958-08-01", "1958-08-02", "1958-08-05"])
    assert any("trou" in p for p in time_problems(ds))

    late = sound_dataset(first_day="2000-01-01")
    assert any("commence le 2000-01-01" in p for p in time_problems(late))

    ds = sound_dataset()
    parsed = parse_filename("T_QUOT_SIM2_19580801-20261130.nc")
    assert any("fin annoncé 20261130" in p for p in _check_time(ds, parsed))


def test_variable_defects():
    ds = sound_dataset()
    assert _check_variable(ds, "T") == []

    assert "absente" in _check_variable(ds, "ETP")[0]

    ds64 = ds.assign(T=ds["T"].astype("float64"))
    assert any("float64" in p for p in _check_variable(ds64, "T"))

    bare = ds.copy()
    bare["T"].attrs = {k: v for k, v in ds["T"].attrs.items() if k != "units"}
    assert any("« units » manquant" in p for p in _check_variable(bare, "T"))

    nocrs = ds.drop_vars("crs")
    assert any("crs" in p for p in _check_variable(nocrs, "T"))


def test_what_ncrcat_did_to_attributes():
    """ncrcat -A wrote a reversed name; NCO 5.0.6 annotated cell_methods."""
    reversed_name = sound_dataset()
    reversed_name["T"].attrs["eulaVlliF_"] = np.float32(np.nan)
    assert any("inversé" in p for p in _check_variable(reversed_name, "T"))

    twice = sound_dataset()
    twice["T"].attrs["cell_methods"] = "time: sum time: mean"
    assert any("plusieurs méthodes" in p for p in _check_variable(twice, "T"))

    on_axis = sound_dataset()
    on_axis["time"].attrs["cell_methods"] = "time: mean"
    assert any("coordonnées time" in p for p in _check_variable(on_axis, "T"))


def test_grid_defects():
    ds = sound_dataset()
    assert _check_grid(ds, "T") == []

    narrow = ds.isel(x=slice(1, None))
    assert any("134 x 142" in p for p in _check_grid(narrow, "T"))

    crowded = ds.copy(deep=True)
    crowded["T"].values[:] = 1.0
    assert any("plus de 9892" in p for p in _check_grid(crowded, "T"))

    thinned = ds.copy(deep=True)
    thinned["T"].values[-1, 0, 0] = np.nan
    assert any("dernier pas" in p for p in _check_grid(thinned, "T"))

    reversed_axis = ds.isel(x=slice(None, None, -1))
    assert any("« x » non strictement" in p for p in _check_grid(reversed_axis, "T"))


NEGATIVE_CASE = ROOT / "04_data-output-prod" / "T_QUOT_SIM2_latest-19580801-20260802.nc"


@pytest.mark.skipif(not NEGATIVE_CASE.exists(), reason="negative case not on disk")
def test_the_file_that_went_online_on_4_august_2026_is_refused():
    problems = check_file(NEGATIVE_CASE)
    assert any("en double" in p for p in problems)
    assert any("non monotone" in p for p in problems)
