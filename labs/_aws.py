"""Shared by the Python lab scripts: a boto3 session that also works with an `aws login` session, and stack outputs."""
import json
from datetime import datetime, timedelta, timezone
import shutil
import subprocess
import time
import urllib.error
import urllib.request

import boto3
from botocore.credentials import RefreshableCredentials
from botocore.session import get_session

REGION = "us-east-1"


def session():
    try:
        s = boto3.Session(region_name=REGION)
        s.get_credentials().get_frozen_credentials()
        return s
    except Exception:  # boto3 needs botocore[crt] for `aws login`; borrow the CLI's temporary credentials instead
        # They last minutes, not hours, so ask the CLI again whenever they are about to expire (long labs: 11.3).
        creds = RefreshableCredentials.create_from_metadata(metadata=_cli_credentials(), refresh_using=_cli_credentials,
                                                            method="aws-cli-export")
        bs = get_session()
        bs._credentials = creds
        return boto3.Session(botocore_session=bs, region_name=REGION)


def _cli_credentials():
    c = json.loads(subprocess.run([shutil.which("aws") or "aws", "configure", "export-credentials"],
                                  capture_output=True, text=True, check=True).stdout)
    expiry = c.get("Expiration") or (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    return {"access_key": c["AccessKeyId"], "secret_key": c["SecretAccessKey"], "token": c.get("SessionToken"),
            "expiry_time": expiry}


def outputs(sess, stack):
    out = sess.client("cloudformation").describe_stacks(StackName=stack)["Stacks"][0]["Outputs"]
    return {o["OutputKey"]: o["OutputValue"] for o in out}


def submit(api, text, user="lab"):
    """Create a job through Brief's API and upload the document with the presigned URL. Returns the job id."""
    req = urllib.request.Request(f"{api}/jobs", method="POST", headers={"x-user": user})
    for attempt in range(6):  # a burst can hit the account's Lambda concurrency limit: 429/503, so back off and retry
        try:
            with urllib.request.urlopen(req) as r:
                job = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 503) or attempt == 5:
                raise
            time.sleep(0.5 * 2 ** attempt)
    put = urllib.request.Request(job["upload_url"], data=text.encode("utf-8"), method="PUT")
    urllib.request.urlopen(put).close()
    return job["job_id"]
