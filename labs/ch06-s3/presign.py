"""Lesson 6.6: the server's half of a direct upload. It signs a URL that allows ONE action (PUT this key) for a few
minutes; the client then sends the bytes straight to S3, never through our server.

    python labs/ch06-s3/presign.py <bucket> <file> [--expires 300]

Prints the URL with the signature hidden (it is a short-lived password), then uploads with it the way a browser would.
"""
import argparse
import json
import shutil
import subprocess
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

import boto3
from botocore.config import Config

p = argparse.ArgumentParser()
p.add_argument("bucket")
p.add_argument("file")
p.add_argument("--expires", type=int, default=300)
p.add_argument("--region", default="us-east-1")
a = p.parse_args()

key = f"uploads/{uuid.uuid4().hex[:12]}.txt"


def session():
    """boto3's own credential chain; if it cannot read an `aws login` session (that needs botocore[crt]),
    borrow the CLI's temporary credentials with `aws configure export-credentials`. Nothing is printed."""
    try:
        s = boto3.Session(region_name=a.region)
        s.get_credentials().get_frozen_credentials()
        return s
    except Exception:
        out = subprocess.run([shutil.which("aws") or "aws", "configure", "export-credentials"], capture_output=True,
                             text=True, check=True).stdout
        c = json.loads(out)
        return boto3.Session(aws_access_key_id=c["AccessKeyId"], aws_secret_access_key=c["SecretAccessKey"],
                             aws_session_token=c.get("SessionToken"), region_name=a.region)


s3 = session().client("s3", config=Config(signature_version="s3v4"))
url = s3.generate_presigned_url("put_object", Params={"Bucket": a.bucket, "Key": key, "ContentType": "text/plain"},
                                ExpiresIn=a.expires)
parts = urlsplit(url)
q = parse_qs(parts.query)
print(f"key:      {key}")
print(f"url:      {parts.scheme}://{parts.netloc}{parts.path}")
print(f"allows:   PUT only, for {q['X-Amz-Expires'][0]} s, signed {q['X-Amz-Date'][0]}  (signature hidden)")

body = Path(a.file).read_bytes()
req = urllib.request.Request(url, data=body, method="PUT", headers={"Content-Type": "text/plain"})
with urllib.request.urlopen(req) as r:
    print(f"upload:   HTTP {r.status}, {len(body)} bytes, straight to S3")

try:  # the same URL cannot read the object back: it was signed for PUT
    urllib.request.urlopen(urllib.request.Request(url, method="GET"))
except urllib.error.HTTPError as e:
    print(f"GET with the same URL: HTTP {e.code} (signed for PUT only)")
