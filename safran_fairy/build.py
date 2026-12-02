# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Assemble one continuous NetCDF per variable from the yearly cache.

The rule is the same every day, with no state and no mutation:

    output(VAR) = concat(year_1958, …, year_N)
                  ++ rolling[ days strictly after the end of year_N ]

The yearly files are the only source of truth. The rolling window, which is not
consolidated upstream, never overrides a day a yearly file already covers: it
only extends past the last one. When Météo-France refreshes a year, the
provisional days it had supplied are replaced on their own.

Everything goes through a single "ncrcat", never "ncrcat -A", which writes a
reversed attribute name with NCO 5.2.1, and always with "--no_cll_mth", which
turns off an annotation NCO 5.0.6 adds on its own. See dev/decisions.md.
"""

from __future__ import annotations

import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import netCDF4

import pandas as pd
import xarray as xr

from . import __version__
from .report import Timer, banner, human_size, line, phase, summary

from .tools import build_filename


# Files left by convert.py in convert_dir.
_YEAR = re.compile(r"^(?P<variable>[A-Za-z0-9_]+)_QUOT_SIM2_(?P<year>\d{4})\.nc$")
_ROLLING = re.compile(r"^(?P<variable>[A-Za-z0-9_]+)_QUOT_SIM2_latest\.nc$")


# Every call goes through this list, so that the flag can never be forgotten on
# one of them. "--no_cll_mth" turns off the annotation NCO adds on its own:
# with 5.0.6 a plain concatenation appends "time: mean" to cell_methods and
# puts one on the time coordinate, which is false twice over, ncrcat averaging
# nothing. NCO 5.2.1 does not do it, so the defect depends on the machine. See
# dev/decisions.md.
NCRCAT = ["ncrcat", "-h", "-O", "--no_cll_mth"]


def _run(command: list[str]) -> None:
    """Run an NCO command and refuse to continue quietly if it fails."""
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"échec de « {' '.join(command[:2])} » : "
                           f"{result.stderr.strip() or result.stdout.strip()}")


def inventory(convert_dir) -> dict[str, dict]:
    """
    Sort the converted cache by variable.

    Returns:
        dict: {variable: {"years": {year: Path}, "rolling": Path | None}}
    """
    found: dict[str, dict] = {}
    for path in sorted(Path(convert_dir).glob("*.nc")):
        match = _YEAR.match(path.name)
        if match:
            entry = found.setdefault(match["variable"], {"years": {}, "rolling": None})
            entry["years"][int(match["year"])] = path
            continue
        match = _ROLLING.match(path.name)
        if match:
            entry = found.setdefault(match["variable"], {"years": {}, "rolling": None})
            entry["rolling"] = path
    return found


def _last_day(path: Path) -> pd.Timestamp:
    with xr.open_dataset(path) as ds:
        return pd.Timestamp(ds.time.max().values)


def _first_day(path: Path) -> pd.Timestamp:
    with xr.open_dataset(path) as ds:
        return pd.Timestamp(ds.time.min().values)


def _stamp_provenance(path: Path, years: list[int], tail: Path | None) -> None:
    """
    Rewrite the global attributes ncrcat inherited from its first input.

    Left alone, the assembled file claims to come from the 1958 Parquet alone,
    which is a false provenance statement on the very file that gets published.
    """
    source = f"fichiers annuels {min(years)} à {max(years)}"
    if tail is not None:
        source += ", prolongés par la fenêtre glissante de 60 jours"
    with netCDF4.Dataset(path, "a") as ds:
        ds.setncattr("history", f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} : "
                                f"assemblé par safran-fairy {__version__} depuis les {source}")
        ds.setncattr("source_files", source)


def _bounds(path: Path) -> tuple[str, str]:
    with xr.open_dataset(path) as ds:
        return (f"{pd.Timestamp(ds.time.min().values):%Y%m%d}",
                f"{pd.Timestamp(ds.time.max().values):%Y%m%d}")


def _rolling_tail(rolling: Path, after: pd.Timestamp, work_dir: Path) -> Path | None:
    """
    Extract from the rolling window the days that no yearly file covers.

    Returns None when it brings nothing, which is the normal case on the days
    following an upstream refresh of the current year.
    """
    first_wanted = (after + timedelta(days=1)).strftime("%Y-%m-%d")
    with xr.open_dataset(rolling) as ds:
        available = pd.Timestamp(ds.time.max().values)
    if available <= after:
        return None

    tail = work_dir / f"{rolling.stem}_tail.nc"
    _run(NCRCAT + ["-d", f"time,{first_wanted},", str(rolling), str(tail)])
    return tail


def _sweep(output_dir: Path) -> list[Path]:
    """
    Remove what an interrupted assembly left behind.

    Three traces are possible, depending on where the run stopped: the tail of
    the rolling window, the temporary file of ncrcat, and the output under its
    provisional name. None is picked up by clean_local, whose rule is about
    valid output names, and the first one is enough to make a check of the
    whole folder fail on "nom de fichier non conforme".

    It is rare, but nothing else does it, and it costs three globs.
    """
    leftovers = [p for pattern in ("*_tail.nc", "*_QUOT_SIM2_tmp.nc", "*.ncrcat.tmp")
                 for p in output_dir.glob(pattern)]
    for p in leftovers:
        p.unlink(missing_ok=True)
    if leftovers:
        line(f"{len(leftovers)} reste(s) d'un assemblage interrompu retiré(s) : "
             f"{', '.join(sorted(p.name for p in leftovers))}")
    return leftovers


def _up_to_date(target: Path, inputs: list[Path]) -> bool:
    """
    Whether an already assembled file can be left alone.

    The name alone never settles it: it only carries the first and last day, and
    Météo-France revises the running year without moving its end date. In July
    2026 that changed 73 % of the cells while the coverage stayed the same. So a
    refreshed input, which is rewritten and therefore newer, always wins.
    """
    if not target.exists():
        return False
    mtime = target.stat().st_mtime
    return all(p.stat().st_mtime <= mtime for p in inputs)


def build_variable(variable: str, entry: dict, output_dir: Path, *,
                   force: bool = False) -> Path:
    """
    Build the output file of one variable and return its path.

    The file is written under a temporary name, then renamed after its real
    coverage, read from the result rather than deduced from the inputs.
    """
    years = entry["years"]
    if not years:
        raise RuntimeError(f"{variable} : aucun fichier annuel dans le cache")

    ordered = [years[y] for y in sorted(years)]
    last_year_day = _last_day(ordered[-1])

    # The coverage is known before assembling anything: only the time axis of
    # the last yearly file and of the rolling window is read.
    end = last_year_day
    if entry["rolling"]:
        end = max(end, _last_day(entry["rolling"]))
    inputs = ordered + ([entry["rolling"]] if entry["rolling"] else [])
    target = output_dir / build_filename(
        variable, f"{_first_day(ordered[0]):%Y%m%d}", f"{end:%Y%m%d}")
    if not force and _up_to_date(target, inputs):
        line(f"{variable:12s} déjà à jour, {target.name}")
        return target

    pieces = list(ordered)
    tail = None
    if entry["rolling"]:
        tail = _rolling_tail(entry["rolling"], last_year_day, output_dir)
        if tail:
            pieces.append(tail)

    tmp = output_dir / f"{variable}_QUOT_SIM2_tmp.nc"
    with Timer() as timer:
        _run(NCRCAT + [str(p) for p in pieces] + [str(tmp)])
        if tail:
            tail.unlink(missing_ok=True)
        _stamp_provenance(tmp, sorted(years), tail)
        first_day, last_day = _bounds(tmp)
        output = output_dir / build_filename(variable, first_day, last_day)
        tmp.replace(output)

    extra = " + glissant" if tail else ""
    line(f"{variable:12s} {len(ordered):2d} année(s){extra:11s} "
         f"{human_size(output.stat().st_size):>8s}   {timer}   {output.name}")
    return output


def build(convert_dir, output_dir, *, variables: list[str] | None = None,
          force: bool = False) -> list[Path]:
    """
    Assemble one continuous record per variable from the yearly cache.

    Args:
        convert_dir (str | Path):        cache of NetCDF per variable and year.
        output_dir (str | Path):         output folder, created if missing.
        variables (list[str], optional): variables to assemble. If None, every
                                         one present in the cache.
        force (bool):                    assemble again even an output that is
                                         up to date.

    Returns:
        list[Path]: the assembled files, one per variable.
    """
    banner("build")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _sweep(output_dir)

    found = inventory(convert_dir)
    if variables:
        unknown = sorted(set(variables) - set(found))
        if unknown:
            raise RuntimeError(f"absente(s) du cache : {', '.join(unknown)}")
        found = {v: found[v] for v in variables}

    phase("ASSEMBLAGE", f"{len(found)} variable(s)")

    built = []
    with Timer() as total:
        for variable in sorted(found):
            built.append(build_variable(variable, found[variable], output_dir,
                                        force=force))

    summary({"sorties": len(built),
             "volume": human_size(sum(f.stat().st_size for f in built)),
             "durée": str(total)})
    return built
