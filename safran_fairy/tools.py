# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared helpers, kept free of any dependency on the rest of the package."""

from __future__ import annotations

import re


# Two shapes are accepted on purpose, for as long as both coexist on the S3
# bucket: the target one, a single file per variable, and the legacy one that
# carried a historical / previous / latest token. "version" is None on the
# target shape.
_FILENAME = re.compile(
    r"^(?P<variable>[A-Za-z0-9_]+)_QUOT_SIM2_"
    r"(?:(?P<version>historical|previous|latest)-)?"
    r"(?P<first_day>\d{8})-(?P<last_day>\d{8})\.nc$"
)


def parse_filename(name: str) -> dict | None:
    """
    Read the name of a NetCDF file produced by the pipeline.

    Args:
        name (str): file name alone, without its folder.
                    E.g. "T_QUOT_SIM2_19580801-20260901.nc"

    Returns:
        dict | None: keys "variable", "version", "first_day" and "last_day",
                     or None if the name does not match. "version" is None
                     on a file of the target naming.
    """
    match = _FILENAME.match(name)
    if not match:
        return None
    return match.groupdict()


def build_filename(variable: str, first_day: str, last_day: str) -> str:
    """
    Build the name of an output file, in the target naming.

    Args:
        variable (str):  Météo-France variable name. E.g. "TINF_H"
        first_day (str): first day of the record, as YYYYMMDD.
        last_day (str):  last day of the record, as YYYYMMDD.

    Returns:
        str: e.g. "TINF_H_QUOT_SIM2_19580801-20260901.nc"
    """
    return f"{variable}_QUOT_SIM2_{first_day}-{last_day}.nc"
