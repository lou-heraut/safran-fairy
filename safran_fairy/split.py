# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cut each source CSV into one Parquet file per climate variable.

The CSV are read in chunks: a yearly file weighs several hundred megabytes
uncompressed and holds 26 variables side by side.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .report import banner, human_size, line, phase, summary


ID_COLUMNS = ["LAMBX", "LAMBY", "DATE"]
CHUNK_SIZE = 500_000


def split_file(csv_file, split_dir, *, variables: list[str] | None = None,
               chunk_size: int = CHUNK_SIZE) -> list[Path]:
    """
    Cut one CSV into one Parquet file per variable.

    Args:
        csv_file (str | Path):           expanded CSV to cut.
        split_dir (str | Path):          output folder, created if missing.
        variables (list[str], optional): variables to extract. If None, all
                                         of them. Lightens a trial on one.
        chunk_size (int):                number of rows read at a time.

    Returns:
        list[Path]: the Parquet files written.
    """
    csv_file = Path(csv_file)
    split_dir = Path(split_dir)
    split_dir.mkdir(parents=True, exist_ok=True)
    base_name = csv_file.stem

    header = pd.read_csv(csv_file, sep=";", nrows=0)
    available = [c for c in header.columns if c not in ID_COLUMNS]

    if variables is None:
        wanted = available
    else:
        wanted = [v for v in variables if v in available]
        missing = sorted(set(variables) - set(available))
        if missing:
            raise RuntimeError(f"{csv_file.name} : variable(s) absente(s) "
                               f"du CSV : {', '.join(missing)}")

    outputs = {var: split_dir / f"{var}_{base_name}.parquet" for var in wanted}
    writers: dict[str, pq.ParquetWriter] = {}

    columns = ID_COLUMNS + wanted
    try:
        for chunk in pd.read_csv(csv_file, sep=";", usecols=columns,
                                 chunksize=chunk_size):
            for var in wanted:
                table = pa.Table.from_pandas(chunk[ID_COLUMNS + [var]],
                                             preserve_index=False)
                if var not in writers:
                    writers[var] = pq.ParquetWriter(outputs[var], table.schema,
                                                    compression="snappy")
                writers[var].write_table(table)
    finally:
        for writer in writers.values():
            writer.close()

    return list(outputs.values())


def split(raw_dir, split_dir, files=None, *, variables: list[str] | None = None,
          verbose: bool = True) -> list[Path]:
    """
    Cut the raw CSV into Parquet files, one per variable and per source file.

    Args:
        raw_dir (str | Path):            folder of the expanded CSV.
        split_dir (str | Path):          output folder, created if missing.
        files (list[Path], optional):    CSV to cut. If None, every *.csv of
                                         raw_dir.
        variables (list[str], optional): variables to extract. If None, all
                                         of them.
        verbose (bool):                  False when the caller reports by
                                         itself, as the processing loop does.

    Returns:
        list[Path]: every Parquet file written, in a flat list.
    """
    Path(split_dir).mkdir(parents=True, exist_ok=True)
    if files is None:
        files = sorted(Path(raw_dir).glob("*.csv"))

    if verbose:
        banner("split")
        phase("DÉCOUPAGE", f"{len(files)} fichier(s) source")

    parquet_files: list[Path] = []
    for i, file in enumerate(files, 1):
        written = split_file(file, split_dir, variables=variables)
        parquet_files += written
        if verbose:
            line(f"[{i}/{len(files)}] {Path(file).name} → "
                 f"{len(written)} variable(s)")

    if verbose:
        summary({"Parquet": len(parquet_files),
                 "volume": human_size(sum(f.stat().st_size for f in parquet_files))})
    return parquet_files
