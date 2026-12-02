# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Everything the pipeline does on the S3 bucket, through a single client.

The client is made once by s3_client() and handed to every function that needs
it. Each function used to build its own from four credential arguments, some
with defaults read from the environment when the module was imported.

A prefix is always taken as a folder: "data/safran-fairy" lists what lies under
"data/safran-fairy/", never a sibling such as "data/safran-fairy-test/".
"""

from __future__ import annotations

import json
import mimetypes
from pathlib import Path

import boto3

from .report import Timer, banner, human_size, line, summary


def s3_client(endpoint: str, region: str, access_key: str | None,
              secret_key: str | None):
    """
    The S3 client every other function of the package receives.

    Args:
        endpoint (str):          URL of the S3 service.
        region (str):            region name the service expects.
        access_key (str | None): credentials. When None, boto3 looks for them
        secret_key (str | None): in its usual places.
    """
    return boto3.client("s3", endpoint_url=endpoint, region_name=region,
                        aws_access_key_id=access_key,
                        aws_secret_access_key=secret_key)


def s3_objects(s3, bucket: str, prefix: str = ""):
    """
    Every object under a prefix, as listed by S3: "Key", "Size", "LastModified".

    One page holds at most a thousand objects, hence the paginator.
    """
    folder = prefix.strip("/") + "/" if prefix.strip("/") else ""
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket,
                                                             Prefix=folder):
        yield from page.get("Contents", [])


def apply_s3_bucket_policy(s3, bucket: str) -> None:
    """Make every object of the bucket readable by anyone, once and for all."""
    policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "PublicRead",
            "Effect": "Allow",
            "Principal": "*",
            "Action": "s3:GetObject",
            "Resource": f"arn:aws:s3:::{bucket}/*",
        }],
    }
    s3.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
    line(f"✅ Policy appliquée sur {bucket}")


def apply_s3_bucket_cors(s3, bucket: str) -> None:
    """Let a web page read the bucket from any origin, as STAC Browser does."""
    cors = {
        "CORSRules": [{
            "AllowedOrigins": ["*"],
            "AllowedMethods": ["GET"],
            "AllowedHeaders": ["*"],
            "MaxAgeSeconds": 3000,
        }],
    }
    s3.put_bucket_cors(Bucket=bucket, CORSConfiguration=cors)
    line(f"✅ CORS appliqué sur {bucket}")


def list_s3_files(s3, bucket: str, prefix: str = "",
                  verbose: bool = False) -> list[str]:
    """
    List the keys under a prefix of the bucket.

    Quiet by default: in the chain it serves a computation, and its caller
    reports on what it does with it. It used to print one line per key, 106
    lines without a timestamp in the middle of the catalogue upload, for a
    list nobody reads. "verbose" keeps it useful interactively.
    """
    keys = [obj["Key"] for obj in s3_objects(s3, bucket, prefix)]
    if verbose:
        for key in keys:
            line(key)
        summary({"objets": len(keys), "préfixe": f"{bucket}/{prefix}"})
    return keys


def to_upload(s3, bucket: str, prefix: str,
              files: list[Path]) -> tuple[list[Path], list[Path]]:
    """
    Separate the files to send from the ones the bucket already has.

    The decision is made by looking at the bucket, never at whether the file
    was just rebuilt: otherwise an upload that failed the day before would
    never be caught up, and since assembling now skips what is up to date,
    nothing else would fix it.

    Args:
        files (list[Path]): candidate files, compared by name with the objects
                            directly under the prefix.

    Returns:
        tuple[list[Path], list[Path]]: those to send, those already online.

    Notes:
        - The comparison is on presence and size. The ETag cannot serve: boto3
          sends these files in several parts, and the ETag is then not the
          MD5 sum of the content.
        - Two different contents of exactly the same size would slip through.
          On compressed NetCDF files of several hundred megabytes this is
          highly unlikely, but it is not a proof: the comparison can become
          exact now that the catalogue carries "file:checksum".
    """
    remote_sizes = {Path(obj["Key"]).name: obj["Size"]
                    for obj in s3_objects(s3, bucket, prefix)}
    to_send, unchanged = [], []
    for path in map(Path, files):
        if remote_sizes.get(path.name) == path.stat().st_size:
            unchanged.append(path)
        else:
            to_send.append(path)
    return to_send, unchanged


def get_content_type(filename) -> str:
    content_type, _ = mimetypes.guess_type(filename)
    return content_type or "application/octet-stream"


def upload_s3(s3, bucket: str, prefix: str, files: list[Path],
              keys: list | None = None) -> list[Path]:
    """
    Send files to the bucket, one by one.

    Args:
        files (list[Path]):    local files to send.
        keys (list, optional): their keys under the prefix, which may hold
                               folders. If None, the file names.

    Returns:
        list[Path]: the files that could not be sent, empty if all went.
    """
    banner("upload")

    if keys is None:
        keys = [Path(f).name for f in files]

    failed = []
    for i, (path, key) in enumerate(zip(files, keys), 1):
        s3_key = "/".join(part for part in (prefix.strip("/"), str(key).strip("/"))
                          if part)
        try:
            size = Path(path).stat().st_size
            with Timer() as timer:
                s3.upload_file(str(path), bucket, s3_key,
                               ExtraArgs={"ContentType": get_content_type(path)})
            line(f"[{i}/{len(files)}] {Path(s3_key).name:52s} "
                 f"{human_size(size):>8s}   {timer}")
        except Exception as error:
            line(f"❌ {Path(s3_key).name} : {error}")
            failed.append(path)

    summary({"envoyés": len(files) - len(failed), "échecs": len(failed)})
    return failed


def delete_s3_files(s3, bucket: str, keys: list[str]) -> None:
    """Delete objects from the bucket, by their full keys."""
    for key in keys:
        s3.delete_object(Bucket=bucket, Key=key)
        line(f"🗑️  {key}")
    summary({"supprimés": len(keys)})
