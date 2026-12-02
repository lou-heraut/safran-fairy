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
from .split import split


def wanted_variables(METADATA_VARIABLES_FILE, variables=None) -> list[str]:
    """The requested variables, or every one the metadata file describes."""
    if variables:
        return list(variables)
    return list(pd.read_csv(METADATA_VARIABLES_FILE)["variable"])


def already_converted(source: Path, variables, CONVERT_DIR) -> bool:
    """
    Whether every yearly NetCDF of this source exists and is newer than it.

    This rule is what makes walking through every source free, and therefore
    what allows never restricting the processing to the last downloaded
    batch: measured at 6 ms for 70 sources over 26 variables.
    """
    year = source.name[: -len(".csv.gz")].split("QUOT_SIM2_")[-1]
    mtime = source.stat().st_mtime
    targets = [Path(CONVERT_DIR) / f"{v}_QUOT_SIM2_{year}.nc" for v in variables]
    return all(c.exists() and c.stat().st_mtime >= mtime for c in targets)


def process(sources, DOWNLOAD_DIR, RAW_DIR, SPLIT_DIR, CONVERT_DIR,
            METADATA_VARIABLES_FILE, METADATA_GRID_FILE=None,
            variables=None, overwrite=False) -> list[Path]:
    """
    Process the source files one by one, from .csv.gz to yearly NetCDF.

    Args:
        sources (list[Path]):            .csv.gz files to process.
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
    requested = wanted_variables(METADATA_VARIABLES_FILE, variables)
    banner("traitement")
    phase("TRAITEMENT", f"{len(sources)} fichier(s) source, "
                        f"{len(requested)} variable(s)")

    processed, skipped, volume = [], 0, 0
    with Timer() as total:
        for i, source in enumerate(sources, 1):
            source = Path(source)
            position = f"[{i}/{len(sources)}] {source.name:26s}"

            if not overwrite and already_converted(source, requested, CONVERT_DIR):
                skipped += 1
                line(f"{position} déjà converti, ignoré")
                continue

            with Timer() as timer:
                csv_files = decompress(DOWNLOAD_DIR, RAW_DIR, [source],
                                       verbose=False)
                raw_bytes = sum(Path(f).stat().st_size for f in csv_files)
                parquet_files = split(RAW_DIR, SPLIT_DIR, csv_files,
                                      variables=variables, verbose=False)
                netcdf = convert(SPLIT_DIR, CONVERT_DIR, METADATA_VARIABLES_FILE,
                                 parquet_files,
                                 METADATA_GRID_FILE=METADATA_GRID_FILE,
                                 verbose=False)
                for intermediate in list(csv_files) + list(parquet_files):
                    Path(intermediate).unlink(missing_ok=True)

            volume += raw_bytes
            processed.append(source)
            line(f"{position} {human_size(raw_bytes):>9s} → {len(netcdf):2d} NetCDF   {timer}")

    summary({"sources": len(sources), "traitées": len(processed), "ignorées": skipped,
             "lu": human_size(volume), "durée": str(total)})
    return processed
