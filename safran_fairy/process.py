# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decompress, split and convert, one source file at a time.

Running a whole stage before moving to the next made 44 Go of intermediates
coexist, all dead as soon as the next stage had read them. In a loop the peak
drops below 1 Go, and the chain becomes resumable where it stopped.

The three steps are told to keep quiet: their own banners and summaries were
written for a run where each happened once, and repeating them for every source
buries the one thing worth reading. This module reports instead, one line per
file.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .convert import convert
from .decompress import decompress
from .report import Timer, banner, human_size, line, phase, summary
from .sources import data_sources
from .split import split


def wanted_variables(variables_file, variables=None) -> list[str]:
    """The requested variables, or every one the metadata file describes."""
    if variables:
        return list(variables)
    return list(pd.read_csv(variables_file)["variable"])


def already_converted(source: Path, variables, convert_dir) -> bool:
    """
    Whether every yearly NetCDF of this source exists and is newer than it.

    This rule is what makes walking through every source free, and therefore
    what allows never restricting the processing to the last downloaded
    batch: measured at 6 ms for 70 sources over 26 variables.
    """
    year = source.name[: -len(".csv.gz")].split("QUOT_SIM2_")[-1]
    mtime = source.stat().st_mtime
    targets = [Path(convert_dir) / f"{v}_QUOT_SIM2_{year}.nc" for v in variables]
    return all(c.exists() and c.stat().st_mtime >= mtime for c in targets)


def process(download_dir, raw_dir, split_dir, convert_dir, files=None, *,
            variables_file, grid_file, variables=None,
            overwrite=False) -> list[Path]:
    """
    Process the source files one by one, from .csv.gz to yearly NetCDF.

    Args:
        files (list[Path], optional):    .csv.gz files to process. If None,
                                         every data source of download_dir:
                                         never only the ones just downloaded,
                                         since the cache can be incomplete for
                                         other reasons, an interrupted run or a
                                         folder emptied by hand.
        variables_file (str | Path):     table of the variables.
        grid_file (str | Path):          reference grid.
        variables (list[str], optional): variables to extract. If None, all
                                         of them.
        overwrite (bool):                process again even what is already
                                         converted.

    Returns:
        list[Path]: the source files actually processed.

    Notes:
        - The CSV and Parquet files are only deleted once the conversion has
          succeeded: a failure leaves something to look at.
    """
    if files is None:
        files = data_sources(download_dir)
    requested = wanted_variables(variables_file, variables)
    banner("traitement")
    phase("TRAITEMENT", f"{len(files)} fichier(s) source, "
                        f"{len(requested)} variable(s)")

    processed, skipped, volume = [], 0, 0
    with Timer() as total:
        for i, source in enumerate(files, 1):
            source = Path(source)
            position = f"[{i}/{len(files)}] {source.name:26s}"

            if not overwrite and already_converted(source, requested, convert_dir):
                skipped += 1
                line(f"{position} déjà converti, ignoré")
                continue

            with Timer() as timer:
                csv_files = decompress(download_dir, raw_dir, [source],
                                       verbose=False)
                raw_bytes = sum(Path(f).stat().st_size for f in csv_files)
                parquet_files = split(raw_dir, split_dir, csv_files,
                                      variables=variables, verbose=False)
                netcdf = convert(split_dir, convert_dir, parquet_files,
                                 variables_file=variables_file,
                                 grid_file=grid_file, verbose=False)
                for intermediate in list(csv_files) + list(parquet_files):
                    Path(intermediate).unlink(missing_ok=True)

            volume += raw_bytes
            processed.append(source)
            line(f"{position} {human_size(raw_bytes):>9s} → {len(netcdf):2d} NetCDF   {timer}")

    summary({"sources": len(files), "traitées": len(processed), "ignorées": skipped,
             "lu": human_size(volume), "durée": str(total)})
    return processed
