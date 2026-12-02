# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Expand the downloaded .csv.gz into raw CSV."""

from __future__ import annotations

import gzip
import shutil
from pathlib import Path

from .report import banner, human_size, line, phase, summary
from .sources import is_data_filename


def decompress_file(gz_file, RAW_DIR) -> Path:
    """Expand one .gz into RAW_DIR and return the path of the CSV."""
    output_file = Path(RAW_DIR) / Path(gz_file).stem
    with gzip.open(gz_file, "rb") as source, open(output_file, "wb") as target:
        shutil.copyfileobj(source, target)
    return output_file


def decompress(DOWNLOAD_DIR, RAW_DIR, downloaded_files=None,
               verbose: bool = True) -> list[Path]:
    """
    Expand the .csv.gz into raw CSV.

    Args:
        DOWNLOAD_DIR (str | Path): folder of the .csv.gz.
        RAW_DIR (str | Path):      destination folder, created if missing.
        downloaded_files (list[Path], optional): files to expand. If None,
                                                 every recognised .csv.gz.
        verbose (bool):            False when the caller reports by itself,
                                   as the processing loop does.

    Returns:
        list[Path]: the CSV written.
    """
    Path(RAW_DIR).mkdir(parents=True, exist_ok=True)
    if downloaded_files is None:
        downloaded_files = sorted(f for f in Path(DOWNLOAD_DIR).glob("*.csv.gz")
                                  if is_data_filename(f.name))

    if verbose:
        banner("decompress")
        phase("DÉCOMPRESSION", f"{len(downloaded_files)} fichier(s)")

    decompressed = []
    for i, file in enumerate(downloaded_files, 1):
        output_file = decompress_file(file, RAW_DIR)
        decompressed.append(output_file)
        if verbose:
            line(f"[{i}/{len(downloaded_files)}] {Path(file).name} → "
                 f"{human_size(output_file.stat().st_size)}")

    if verbose:
        summary({"fichiers": len(decompressed),
                 "volume": human_size(sum(f.stat().st_size for f in decompressed))})
    return decompressed
