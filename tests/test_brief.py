"""End-to-end test of Brief on moto (fake AWS, no cost).

The Lambda code is loaded straight from infra/brief.yaml, so the test checks the exact code you deploy.
"""
import json
import os
import sys
import types
import urllib.request  # noqa: F401  (ingest imports urllib.parse)
from pathlib import Path

import boto3
import pytest
from cfnlint.decode import cfn_yaml
from moto import mock_aws

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "worker"))

import summarize  # noqa: E402
import worker  # noqa: E402

TEMPLATE = cfn_yaml.load(str(ROOT / "infra" / "brief.yaml"))
BUCKET, TABLE = "brief-test-docs", "brief-jobs"
DOC = (
    "Cloud providers rent computers by the second. "
    "A queue lets slow work happen later without making users wait. "
    "Workers read messages from the queue and write results to storage. "
    "Retries are normal, so every worker must be safe to run twice. "
    "Billing follows usage, which is why idle resources should be deleted."
)


def load_lambda(logical_id):
    code = TEMPLATE["Resources"][logical_id]["Properties"]["Code"]["ZipFile"]
    module = types.ModuleType(logical_id)
    exec(compile(code, logical_id, "exec"), module.__dict__)
    return module


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket=BUCKET)
        ddb = boto3.resource("dynamodb")
        table = ddb.create_table(
            TableName=TABLE,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "job_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "N"},
            ],
            KeySchema=[{"AttributeName": "job_id", "KeyType": "HASH"}],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "by_user",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )
        queue_url = boto3.client("sqs").create_queue(QueueName="brief-jobs")["QueueUrl"]
        monkeypatch.setenv("TABLE_NAME", TABLE)
        monkeypatch.setenv("BUCKET_NAME", BUCKET)
        monkeypatch.setenv("QUEUE_URL", queue_url)
        yield {"s3": s3, "table": table, "sqs": boto3.client("sqs"), "queue_url": queue_url}


def http(api, method, path, user="ana"):
    event = {"requestContext": {"http": {"method": method}}, "rawPath": path, "headers": {"x-user": user}}
    response = api.handler(event, None)
    return response["statusCode"], json.loads(response["body"])


def upload_and_ingest(aws, ingest, job_id, text=DOC):
    key = f"uploads/{job_id}.txt"
    aws["s3"].put_object(Bucket=BUCKET, Key=key, Body=text.encode())
    return ingest.handler({"Records": [{"s3": {"object": {"key": key}}}]}, None)


def receive(aws):
    return aws["sqs"].receive_message(QueueUrl=aws["queue_url"], MaxNumberOfMessages=10).get("Messages", [])


def test_full_flow_extractive(aws):
    api, ingest = load_lambda("ApiFunction"), load_lambda("IngestFunction")
    code, created = http(api, "POST", "/jobs")
    assert code == 201 and "upload_url" in created
    job_id = created["job_id"]

    assert upload_and_ingest(aws, ingest, job_id) == {"queued": 1}
    assert http(api, "GET", f"/jobs/{job_id}")[1]["status"] == "QUEUED"

    [message] = receive(aws)
    done = worker.process(message["Body"], aws["table"], aws["s3"], BUCKET, summarizer=lambda t: summarize.summarize(t, "extractive"))
    assert done is True

    code, job = http(api, "GET", f"/jobs/{job_id}")
    assert job["status"] == "DONE" and job["model_calls"] == 1 and "summary_url" in job
    summary = aws["s3"].get_object(Bucket=BUCKET, Key=f"summaries/{job_id}.txt")["Body"].read().decode()
    assert len(summarize.split_sentences(summary)) == 3

    code, listing = http(api, "GET", "/jobs")
    assert [j["job_id"] for j in listing["jobs"]] == [job_id]


def test_duplicate_message_does_not_call_model_twice(aws):
    api, ingest = load_lambda("ApiFunction"), load_lambda("IngestFunction")
    job_id = http(api, "POST", "/jobs")[1]["job_id"]
    upload_and_ingest(aws, ingest, job_id)
    upload_and_ingest(aws, ingest, job_id)  # S3 may deliver the same event twice
    messages = receive(aws)
    assert len(messages) == 2

    calls = []

    def fake_model(text):
        calls.append(text)
        return {"summary": "short", "input_tokens": 120, "output_tokens": 20, "model": "fake"}

    results = [worker.process(m["Body"], aws["table"], aws["s3"], BUCKET, summarizer=fake_model) for m in messages]
    assert results == [True, True]
    assert len(calls) == 1


def test_crash_after_model_call_reuses_summary(aws):
    api, ingest = load_lambda("ApiFunction"), load_lambda("IngestFunction")
    job_id = http(api, "POST", "/jobs")[1]["job_id"]
    upload_and_ingest(aws, ingest, job_id)
    [message] = receive(aws)

    # First worker claims, calls the model, writes the summary, then dies before marking DONE.
    assert worker.claim(aws["table"], job_id, now=1000, worker_id="w1") == "claimed"
    aws["s3"].put_object(Bucket=BUCKET, Key=f"summaries/{job_id}.txt", Body=b"written before the crash")

    # Lease still valid: a second worker must leave the message alone.
    assert worker.process(message["Body"], aws["table"], aws["s3"], BUCKET, now=1100, summarizer=pytest.fail) is False
    # Lease expired: second worker finishes the job without a new model call.
    assert worker.process(message["Body"], aws["table"], aws["s3"], BUCKET, now=1000 + worker.LEASE_SECONDS + 1, summarizer=pytest.fail) is True
    job = aws["table"].get_item(Key={"job_id": job_id})["Item"]
    assert job["status"] == "DONE" and job["model"] == "reused" and job["model_calls"] == 0


def test_kill_after_model_call(aws):
    """Lesson 10.5 on fake AWS: a task dies after the model call, before DONE; the message comes back."""
    api, ingest = load_lambda("ApiFunction"), load_lambda("IngestFunction")
    calls = []

    def fake_model(text):
        calls.append(1)
        return {"summary": "short", "input_tokens": 120, "output_tokens": 20, "model": "fake"}

    for idempotent, expected in [(False, 2), (True, 1)]:
        job_id = http(api, "POST", "/jobs")[1]["job_id"]
        upload_and_ingest(aws, ingest, job_id)
        [message] = receive(aws)
        calls.clear()
        original = aws["table"].update_item

        def die_before_done(**kw):  # the first attempt is killed right before it marks DONE
            if ":done" in kw.get("ExpressionAttributeValues", {}):
                raise SystemExit("task killed")
            return original(**kw)

        aws["table"].update_item = die_before_done
        with pytest.raises(SystemExit):
            worker.process(message["Body"], aws["table"], aws["s3"], BUCKET, now=1000, summarizer=fake_model, idempotent=idempotent)
        aws["table"].update_item = original
        later = 1000 + worker.LEASE_SECONDS + 1
        assert worker.process(message["Body"], aws["table"], aws["s3"], BUCKET, now=later, summarizer=fake_model, idempotent=idempotent)
        job = aws["table"].get_item(Key={"job_id": job_id})["Item"]
        assert job["status"] == "DONE" and job["model_calls"] == expected and len(calls) == expected


def test_ingest_ignores_unknown_upload(aws):
    ingest = load_lambda("IngestFunction")
    assert upload_and_ingest(aws, ingest, "not-a-job") == {"queued": 0}
    assert receive(aws) == []


def test_bedrock_summarizer_reads_usage():
    class FakeBedrock:
        def converse(self, **kwargs):
            assert kwargs["modelId"] == "amazon.nova-micro-v1:0"
            return {"output": {"message": {"content": [{"text": " A summary. "}]}}, "usage": {"inputTokens": 95, "outputTokens": 12}}

    result = summarize.bedrock(DOC, client=FakeBedrock())
    assert result == {"summary": "A summary.", "input_tokens": 95, "output_tokens": 12, "model": "amazon.nova-micro-v1:0"}
