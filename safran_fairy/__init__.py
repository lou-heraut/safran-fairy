# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turn the Météo-France SIM2 reanalysis into one NetCDF per climate variable.

Source: "Données changement climatique SIM quotidienne" on data.gouv.fr
        https://www.data.gouv.fr/datasets/6569b27598256cc583c917a7

Typical use:

    from safran_fairy import build, check

    outputs = build("03_data-convert", "04_data-output", variables=["TINF_H"])
    rejected = check(outputs)          # must be empty before publishing
"""

# The single source of the version number: pyproject.toml reads it from here,
# and CITATION.cff repeats it from the first release on, which
# tests/test_version.py checks.
__version__ = "1.0.0.dev0"

from .sources import (Resource, check_inventory, data_resources, data_sources,
                      describe, is_data_filename, list_resources)
from .download import download, remove_orphans
from .decompress import decompress
from .split import split
from .convert import convert
from .process import process, already_converted
from .build import build, inventory
from .check import check, check_catalog, check_file
from .clean import clean_local, clean_s3
from .tools import build_filename, parse_filename
from .bucket import (apply_s3_bucket_cors, apply_s3_bucket_policy,
                     delete_s3_files, list_s3_files, s3_client, s3_objects,
                     to_upload, upload_s3)
from .catalog import STAC_PREFIX, generate_stac_catalog

__all__ = [
    "__version__",
    "Resource", "list_resources", "data_resources", "data_sources", "describe",
    "check_inventory", "is_data_filename",
    "download", "remove_orphans", "decompress", "process", "already_converted",
    "split", "convert", "build", "inventory", "check", "check_file",
    "check_catalog", "clean_local", "clean_s3",
    "parse_filename", "build_filename",
    "s3_client", "s3_objects", "apply_s3_bucket_policy", "apply_s3_bucket_cors",
    "list_s3_files", "to_upload", "upload_s3", "delete_s3_files",
    "STAC_PREFIX", "generate_stac_catalog",
]
