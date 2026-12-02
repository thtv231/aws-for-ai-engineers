"""Shared by the Python lab scripts: a boto3 session that also works with an `aws login` session, and stack outputs."""
import json
import shutil
import subprocess
import urllib.request

import boto3

REGION = "us-east-1"


def session():
    try:
        s = boto3.Session(region_name=REGION)
        s.get_credentials().get_frozen_credentials()
        return s
    except Exception:  # boto3 needs botocore[crt] for `aws login`; borrow the CLI's temporary credentials instead
        c = json.loads(subprocess.run([shutil.which("aws") or "aws", "configure", "export-credentials"],
                                      capture_output=True, text=True, check=True).stdout)
        return boto3.Session(aws_access_key_id=c["AccessKeyId"], aws_secret_access_key=c["SecretAccessKey"],
                             aws_session_token=c.get("SessionToken"), region_name=REGION)


def outputs(sess, stack):
    out = sess.client("cloudformation").describe_stacks(StackName=stack)["Stacks"][0]["Outputs"]
    return {o["OutputKey"]: o["OutputValue"] for o in out}


def submit(api, text, user="lab"):
    """Create a job through Brief's API and upload the document with the presigned URL. Returns the job id."""
    req = urllib.request.Request(f"{api}/jobs", method="POST", headers={"x-user": user})
    with urllib.request.urlopen(req) as r:
        job = json.loads(r.read())
    put = urllib.request.Request(job["upload_url"], data=text.encode("utf-8"), method="PUT")
    urllib.request.urlopen(put).close()
    return job["job_id"]
