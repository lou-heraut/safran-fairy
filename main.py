#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""SAFRAN Fairy: turn the SIM2 reanalysis into one NetCDF per climate variable.

The chain is linear and every step can be run on its own, so that a long rebuild
can be resumed where it stopped:

    download -> decompress -> split -> convert -> build -> check -> upload -> ui

Nothing is ever published without check() having accepted it.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def load_config(config_file):
    """
    Load the configuration, and refuse one that lags behind the template.

    `config.json` is not under version control, so updating the repository
    does not update it: a key added to the code used to end in a bare KeyError
    at start up, saying neither which key nor where to find it.
    """
    with open(config_file) as f:
        config = json.load(f)

    template = Path("config.json.dist")
    if template.exists():
        missing = sorted(set(json.loads(template.read_text())) - set(config))
        if missing:
            raise SystemExit(
                f"\n❌ {config_file} est en retard sur {template}.\n"
                f"   Clé(s) manquante(s) : {', '.join(missing)}\n"
                f"   Les reprendre depuis {template} et relancer.\n")
    return config


def print_welcome(welcome_file):
    if Path(welcome_file).exists():
        print(Path(welcome_file).read_text().rstrip())


load_dotenv()
MODE = os.getenv("MODE")

CONFIG_FILE = os.getenv("CONFIG_FILE")
config = load_config(CONFIG_FILE)

RESOURCES_DIR = Path("resources")
WELCOME_FILE = RESOURCES_DIR / config["WELCOME_FILE"]
METADATA_VARIABLES_FILE = RESOURCES_DIR / config["METADATA_VARIABLES_FILE"]
METADATA_GRID_FILE = RESOURCES_DIR / config["METADATA_GRID_FILE"]
STATE_FILE = config["STATE_FILE"]
DOWNLOAD_DIR = config["DOWNLOAD_DIR"]
RAW_DIR = config["RAW_DIR"]
SPLIT_DIR = config["SPLIT_DIR"]
CONVERT_DIR = config["CONVERT_DIR"]
OUTPUT_DIR = config["OUTPUT_DIR"]
CATALOG_DIR = config["CATALOG_DIR"]
METEO_BASE_URL = config["METEO_BASE_URL"]
METEO_DATASET_ID = config["METEO_DATASET_ID"]
S3_ENDPOINT = config["S3_ENDPOINT"]
S3_BUCKET = config["S3_BUCKET"]
S3_REGION = config["S3_REGION"]
# Folder of the published files on the bucket. The catalogue has its own,
# STAC_PREFIX, beside it.
DATA_PREFIX = "data/" + config["S3_DATA_PREFIX"].strip("/")

if MODE == "dev":
    # Reload the package on each run when main.py is run from IPython. Outside
    # IPython, get_ipython() returns None and the AttributeError is ignored.
    try:
        from IPython import get_ipython
        get_ipython().run_line_magic("load_ext", "autoreload")
        get_ipython().run_line_magic("autoreload", "2")
        print("🔧 Mode développement activé")
    except Exception:
        pass

from safran_fairy import report
from safran_fairy import (STAC_PREFIX, apply_s3_bucket_cors,
                          apply_s3_bucket_policy, build, check, check_catalog,
                          clean_local, clean_s3, convert, decompress,
                          delete_s3_files, download, generate_stac_catalog,
                          list_s3_files, process, s3_client, split, to_upload,
                          upload_s3)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="SAFRAN Fairy : pipeline SIM2 vers NetCDF par variable.")

    parser.add_argument("--setup", action="store_true",
                        help="configure le bucket S3 (policy et CORS), une seule fois")
    parser.add_argument("--all", action="store_true",
                        help="exécute la chaîne complète")

    steps = parser.add_argument_group("étapes")
    for name, help_text in [("download", "télécharge ce qui a changé en amont"),
                            ("decompress", "décompresse les .csv.gz"),
                            ("split", "découpe les CSV par variable"),
                            ("convert", "convertit en NetCDF"),
                            ("build", "assemble une chronique par variable"),
                            ("check", "contrôle les fichiers de sortie"),
                            ("upload", "publie sur le S3"),
                            ("ui", "génère et publie le catalogue STAC"),
                            ("clean", "supprime les versions périmées, en local et sur le S3")]:
        steps.add_argument(f"--{name}", action="store_true", help=help_text)

    parser.add_argument("--variables", nargs="+", metavar="VAR",
                        help="ne traiter que ces variables, ex. --variables TINF_H")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    total = report.Timer().__enter__()

    steps = ["download", "decompress", "split", "convert",
             "build", "check", "upload", "ui"]
    # Purging is maintenance, not a step of the chain: --all does not imply it,
    # since the chain already purges what it supersedes as it goes.
    if not args.setup and not any(getattr(args, e) for e in steps):
        args.all = True
    if args.all:
        for step in steps:
            setattr(args, step, True)

    # Writing to the bucket is reserved to production. A workstation reads the
    # same bucket name from config.json, so a trial run there would otherwise
    # replace the published files and catalogue with whatever it just built.
    # Checked after --all is expanded, since running with no option implies it.
    writes = [f"--{e}" for e in ("setup", "upload", "ui", "clean") if getattr(args, e)]
    if writes and MODE != "prod":
        raise SystemExit(
            f"\n❌ {' '.join(writes)} écrit sur le bucket, ce que seul MODE=prod "
            f"autorise (MODE vaut ici « {MODE} »).\n"
            f"   Pour dérouler la chaîne sans rien publier :\n"
            f"   main.py --download --decompress --split --convert --build --check\n")

    print_welcome(WELCOME_FILE)
    variables = args.variables

    # A single client for the whole run, made only when a step writes to the
    # bucket: no other step talks to it.
    s3 = None
    if writes:
        s3 = s3_client(S3_ENDPOINT, S3_REGION, os.getenv("S3_ACCESS_KEY"),
                       os.getenv("S3_SECRET_KEY"))

    if args.setup:
        apply_s3_bucket_policy(s3, S3_BUCKET)
        apply_s3_bucket_cors(s3, S3_BUCKET)
        return

    csv_files = None
    parquet_files = None
    outputs = None

    if args.download:
        download(METEO_BASE_URL, METEO_DATASET_ID, DOWNLOAD_DIR, STATE_FILE)

    if args.decompress and args.split and args.convert:
        # process() walks every source, never only the ones just downloaded.
        process(DOWNLOAD_DIR, RAW_DIR, SPLIT_DIR, CONVERT_DIR,
                variables_file=METADATA_VARIABLES_FILE,
                grid_file=METADATA_GRID_FILE, variables=variables)
    else:
        # Steps run one by one, for debugging.
        if args.decompress:
            csv_files = decompress(DOWNLOAD_DIR, RAW_DIR)
        if args.split:
            parquet_files = split(RAW_DIR, SPLIT_DIR, csv_files, variables=variables)
        if args.convert:
            convert(SPLIT_DIR, CONVERT_DIR, parquet_files,
                    variables_file=METADATA_VARIABLES_FILE,
                    grid_file=METADATA_GRID_FILE)

    if args.build:
        outputs = build(CONVERT_DIR, OUTPUT_DIR, variables=variables)
        clean_local(OUTPUT_DIR, keep=outputs)

    # Nothing goes online without this passing, whatever the invocation.
    if args.check or args.upload:
        if outputs is None:
            outputs = sorted(Path(OUTPUT_DIR).glob("*.nc"))
        if check(outputs):
            sys.exit(1)

    if args.upload:
        # Compared against the bucket and not against what this run rebuilt: an
        # upload that failed yesterday must still be caught up today.
        to_send, unchanged = to_upload(s3, S3_BUCKET, DATA_PREFIX, outputs)
        report.phase("ENVOI", f"{len(to_send)} à envoyer, "
                              f"{len(unchanged)} déjà en ligne à l'identique")
        if to_send and upload_s3(s3, S3_BUCKET, DATA_PREFIX, to_send):
            sys.exit(1)
        # Purging runs even when nothing was sent: superseded versions may still
        # be online from an earlier run.
        clean_s3(s3, S3_BUCKET, DATA_PREFIX)

    if args.clean:
        clean_local(OUTPUT_DIR)
        clean_s3(s3, S3_BUCKET, DATA_PREFIX)

    if args.ui:
        stac_files = generate_stac_catalog(
            s3, S3_BUCKET, DATA_PREFIX, catalog_dir=CATALOG_DIR,
            output_dir=OUTPUT_DIR, variables_file=METADATA_VARIABLES_FILE,
            grid_file=METADATA_GRID_FILE)

        # The catalogue does not go out unchecked either: for lack of this
        # check, invalid items stayed online for months, and a wrong extent
        # for a month.
        if check_catalog(stac_files, METADATA_VARIABLES_FILE, METADATA_GRID_FILE):
            sys.exit(1)

        keys = [Path(p).relative_to(CATALOG_DIR) for p in stac_files]
        failed = upload_s3(s3, S3_BUCKET, STAC_PREFIX, stac_files, keys)

        # The catalogue online must be exactly the one just written: otherwise
        # the former per variable tree would leave orphan collections and
        # items behind, referenced by nothing.
        expected = {f"{STAC_PREFIX}/{key}" for key in keys}
        stale = [k for k in list_s3_files(s3, S3_BUCKET, STAC_PREFIX)
                 if k not in expected]
        if stale:
            report.phase("PURGE DU CATALOGUE",
                         f"{len(stale)} objet(s) obsolète(s) à retirer")
            delete_s3_files(s3, S3_BUCKET, stale)
        # Like the data: a document that could not be sent fails the run.
        if failed:
            sys.exit(1)

    print()
    report.phase("TERMINÉ", f"en {total}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Interruption par l'utilisateur")
        sys.exit(130)
    except Exception as error:
        print(f"\n❌ Erreur : {error}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
