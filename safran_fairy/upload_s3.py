# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
import os
import json
import time
from pathlib import Path
from .report import banner, human_size, line, summary
import boto3
import mimetypes


    
def apply_s3_bucket_policy(S3_BUCKET: str,
                           S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY"),
                           S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY"),
                           S3_ENDPOINT: str = os.getenv("S3_ENDPOINT"),
                           S3_REGION: str = os.getenv("S3_REGION", "eu-west-1")):
    s3 = boto3.client('s3',
                      aws_access_key_id=S3_ACCESS_KEY,
                      aws_secret_access_key=S3_SECRET_KEY,
                      endpoint_url=S3_ENDPOINT,
                      region_name=S3_REGION)
    policy = json.dumps({
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "PublicRead",
            "Effect": "Allow",
            "Principal": "*",
            "Action": "s3:GetObject",
            "Resource": f"arn:aws:s3:::{S3_BUCKET}/*"
        }]
    })
    try:
        s3.put_bucket_policy(Bucket=S3_BUCKET, Policy=policy)
        print(f"✅ Policy appliquée sur {S3_BUCKET}")
    except Exception as e:
        print(f"❌ Erreur : {str(e)}")

        
def apply_s3_bucket_cors(S3_BUCKET: str,
                         S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY"),
                         S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY"),
                         S3_ENDPOINT: str = os.getenv("S3_ENDPOINT"),
                         S3_REGION: str = os.getenv("S3_REGION", "eu-west-1")):
    s3 = boto3.client('s3',
                      aws_access_key_id=S3_ACCESS_KEY,
                      aws_secret_access_key=S3_SECRET_KEY,
                      endpoint_url=S3_ENDPOINT,
                      region_name=S3_REGION)
    cors = {
        "CORSRules": [{
            "AllowedOrigins": ["*"],
            "AllowedMethods": ["GET"],
            "AllowedHeaders": ["*"],
            "MaxAgeSeconds": 3000
        }]
    }
    try:
        s3.put_bucket_cors(Bucket=S3_BUCKET, CORSConfiguration=cors)
        print(f"✅ CORS appliqué sur {S3_BUCKET}")
    except Exception as e:
        print(f"❌ Erreur : {str(e)}")
        
        
def list_s3_files(S3_BUCKET: str,
                  S3_PREFIX: str = "",
                  extension: str = None,
                  verbose: bool = False,
                  S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY"),
                  S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY"),
                  S3_ENDPOINT: str = os.getenv("S3_ENDPOINT"),
                  S3_REGION: str = os.getenv("S3_REGION")):
    """
    List the files of an S3 bucket.

    Quiet by default: in the chain it serves a computation, and its caller
    reports on what it does with it. It used to print one line per key, 106
    lines without a timestamp in the middle of the catalogue upload, for a
    list nobody reads. "verbose" keeps it useful interactively.
    """
    s3 = boto3.client('s3',
                      aws_access_key_id=S3_ACCESS_KEY,
                      aws_secret_access_key=S3_SECRET_KEY,
                      endpoint_url=S3_ENDPOINT,
                      region_name=S3_REGION)

    paginator = s3.get_paginator('list_objects_v2')
    files = []
    for page in paginator.paginate(Bucket=S3_BUCKET, Prefix=S3_PREFIX):
        for obj in page.get('Contents', []):
            if extension is None or obj['Key'].endswith(extension):
                files.append(obj['Key'])
                if verbose:
                    line(obj['Key'])

    if verbose:
        summary({"objets": len(files), "préfixe": f"{S3_BUCKET}/{S3_PREFIX}"})
    return files


def to_upload(local_paths: list,
              S3_BUCKET: str,
              S3_PREFIX: str = "",
              S3_ACCESS_KEY: str = None,
              S3_SECRET_KEY: str = None,
              S3_ENDPOINT: str = None,
              S3_REGION: str = None) -> tuple:
    """
    Separate the files to send from the ones the bucket already has.

    The decision is made by looking at the bucket, never at whether the file
    was just rebuilt: otherwise an upload that failed the day before would
    never be caught up, and since assembling now skips what is up to date,
    nothing else would fix it.

    Args:
        local_paths (list[Path]): candidate files.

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
    s3 = boto3.client('s3',
                      aws_access_key_id=S3_ACCESS_KEY,
                      aws_secret_access_key=S3_SECRET_KEY,
                      endpoint_url=S3_ENDPOINT,
                      region_name=S3_REGION)

    remote_sizes = {}
    prefix = S3_PREFIX.strip("/") + "/" if S3_PREFIX else ""
    for page in s3.get_paginator('list_objects_v2').paginate(Bucket=S3_BUCKET,
                                                             Prefix=prefix):
        for obj in page.get('Contents', []):
            remote_sizes[Path(obj['Key']).name] = obj['Size']

    to_send, unchanged = [], []
    for path in local_paths:
        path = Path(path)
        size = remote_sizes.get(path.name)
        if size is None or size != path.stat().st_size:
            to_send.append(path)
        else:
            unchanged.append(path)
    return to_send, unchanged


def get_content_type(filename: str) -> str:
    content_type, _ = mimetypes.guess_type(filename)
    return content_type or "application/octet-stream"


def upload_s3(local_paths: list,
              S3_BUCKET: str,
              s3_paths: list = None,
              S3_PREFIX: str = "",
              S3_ACCESS_KEY: str = None,
              S3_SECRET_KEY: str = None,
              S3_ENDPOINT: str = None,
              S3_REGION: str = None) -> list:
    """Upload a list of files to S3."""

    s3 = boto3.client('s3',
                      aws_access_key_id=S3_ACCESS_KEY,
                      aws_secret_access_key=S3_SECRET_KEY,
                      endpoint_url=S3_ENDPOINT,
                      region_name=S3_REGION)

    # Without s3_paths, the local paths serve as keys
    if s3_paths is None:
        s3_paths = local_paths

    banner("upload")

    not_uploaded = []
    for i, (local_path, s3_path) in enumerate(zip(local_paths, s3_paths)):
        s3_key = "/".join([S3_PREFIX.strip("/"), str(s3_path).strip("/")])
        try:
            file_size = os.path.getsize(local_path) / (1024**2)
            start_time = time.time()
            s3.upload_file(
                local_path, S3_BUCKET, s3_key,
                ExtraArgs={'ContentType': get_content_type(local_path)}
            )
            elapsed = time.time() - start_time
            line(f"[{i+1}/{len(local_paths)}] {Path(s3_key).name:52s} "
                 f"{human_size(file_size * 1e6):>8s} à {file_size/elapsed:.1f} Mo/s")
        except Exception as e:
            line(f"❌ {Path(s3_key).name} : {e}")
            not_uploaded.append(local_path)

    summary({"envoyés": len(local_paths) - len(not_uploaded), "échecs": len(not_uploaded)})
    return not_uploaded

def delete_s3_files(keys: list,
                    S3_BUCKET: str,
                    S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY"),
                    S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY"),
                    S3_ENDPOINT: str = os.getenv("S3_ENDPOINT"),
                    S3_REGION: str = os.getenv("S3_REGION", "eu-west-1")):
    s3 = boto3.client('s3',
                      aws_access_key_id=S3_ACCESS_KEY,
                      aws_secret_access_key=S3_SECRET_KEY,
                      endpoint_url=S3_ENDPOINT,
                      region_name=S3_REGION)
    for key in keys:
        s3.delete_object(Bucket=S3_BUCKET, Key=key)
        line(f"🗑️  {key}")
    summary({"supprimés": len(keys)})
