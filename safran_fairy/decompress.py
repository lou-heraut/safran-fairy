# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Expand the downloaded .csv.gz into raw CSV."""

from __future__ import annotations

import gzip
import shutil
from pathlib import Path

from .report import banner, human_size, line, phase, summary
from .sources import data_sources


def decompress_file(gz_file, raw_dir) -> Path:
    """Expand one .gz into raw_dir and return the path of the CSV."""
    output_file = Path(raw_dir) / Path(gz_file).stem
    with gzip.open(gz_file, "rb") as source, open(output_file, "wb") as target:
        shutil.copyfileobj(source, target)
    return output_file


def decompress(download_dir, raw_dir, files=None, *,
               verbose: bool = True) -> list[Path]:
    """
    Expand the .csv.gz into raw CSV.

    Args:
        download_dir (str | Path):    folder of the .csv.gz.
        raw_dir (str | Path):         destination folder, created if missing.
        files (list[Path], optional): files to expand. If None, every data
                                      source of download_dir.
        verbose (bool):               False when the caller reports by itself,
                                      as the processing loop does.

    Returns:
        list[Path]: the CSV written.
    """
    Path(raw_dir).mkdir(parents=True, exist_ok=True)
    if files is None:
        files = data_sources(download_dir)

    if verbose:
        banner("decompress")
        phase("DÉCOMPRESSION", f"{len(files)} fichier(s)")

    decompressed = []
    for i, file in enumerate(files, 1):
        output_file = decompress_file(file, raw_dir)
        decompressed.append(output_file)
        if verbose:
            line(f"[{i}/{len(files)}] {Path(file).name} → "
                 f"{human_size(output_file.stat().st_size)}")

    if verbose:
        summary({"fichiers": len(decompressed),
                 "volume": human_size(sum(f.stat().st_size for f in decompressed))})
    return decompressed
