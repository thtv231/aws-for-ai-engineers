"""Brief v2 (labs/ch08-serverless/brief-v2.yaml) on moto: the api Lambda creates a job, the upload's S3 event runs
the ingest Lambda, which summarizes inline and marks the job DONE. Loads the exact code from the template."""
import json
import types
from pathlib import Path

from cfnlint.decode import cfn_yaml

from test_brief import BUCKET, DOC, aws, http  # noqa: F401  (aws is a pytest fixture)

ROOT = Path(__file__).resolve().parents[1]
V2 = cfn_yaml.load(str(ROOT / "labs/ch08-serverless/brief-v2.yaml"))
FINAL = cfn_yaml.load(str(ROOT / "infra/brief.yaml"))


def code(tpl, logical_id):
    return tpl["Resources"][logical_id]["Properties"]["Code"]["ZipFile"]


def load(logical_id):
    module = types.ModuleType(logical_id)
    exec(compile(code(V2, logical_id), logical_id, "exec"), module.__dict__)
    return module


def test_api_code_is_the_final_stacks():
    assert code(V2, "ApiFunction") == code(FINAL, "ApiFunction")


def test_ingest_embeds_worker_summarizer():
    assert (ROOT / "worker/summarize.py").read_text(encoding="utf-8").strip() in code(V2, "IngestFunction")


def test_upload_to_done(aws, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SUMMARIZER", "extractive")
    api, ingest = load("ApiFunction"), load("IngestFunction")
    status, job = http(api, "POST", "/jobs")
    assert status == 201
    key = f"uploads/{job['job_id']}.txt"
    aws["s3"].put_object(Bucket=BUCKET, Key=key, Body=DOC.encode())
    assert ingest.handler({"Records": [{"s3": {"object": {"key": key}}}]}, None) == {"done": 1}
    status, after = http(api, "GET", f"/jobs/{job['job_id']}")
    assert status == 200 and after["status"] == "DONE" and after["model"] == "extractive" and "summary_url" in after
    summary = aws["s3"].get_object(Bucket=BUCKET, Key=f"summaries/{job['job_id']}.txt")["Body"].read().decode()
    assert summary.count(".") == 3
    # an upload with no job is ignored
    aws["s3"].put_object(Bucket=BUCKET, Key="uploads/nope.txt", Body=b"x")
    assert ingest.handler({"Records": [{"s3": {"object": {"key": "uploads/nope.txt"}}}]}, None) == {"done": 0}
