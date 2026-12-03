"""Brief worker: read jobs from SQS, summarize, store the result. Safe to retry.

Idempotency in three checks:
1. claim(): a conditional update lets only one worker hold a job at a time (with a lease).
2. Before calling the model, look for an existing summary in S3 (a crash after the model call
   but before marking DONE must not pay for the same summary twice).
3. A job already DONE is acknowledged and skipped.

Lab switches (environment, set through the stack parameters; defaults are the production behaviour):
- IDEMPOTENT=false turns checks 1 and 2 off, to show what a retry costs without them (lesson 10.5).
- PAUSE_BEFORE_DONE=N waits N seconds between the model call and DONE: a window to kill the task in (lesson 10.5).
- SIMULATED_MODEL_SECONDS=N adds N seconds to each summary, standing in for model latency (lesson 11.3).
model_calls is counted right after each call, so a call made by a task that dies later is still counted.
"""
import json
import logging
import os
import socket
import time

import boto3
from botocore.exceptions import ClientError

from summarize import summarize

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")

LEASE_SECONDS = int(os.environ.get("LEASE_SECONDS", "300"))
WORKER_ID = os.environ.get("WORKER_ID", socket.gethostname())
IDEMPOTENT = os.environ.get("IDEMPOTENT", "true").lower() != "false"
PAUSE_BEFORE_DONE = float(os.environ.get("PAUSE_BEFORE_DONE", "0"))
SIMULATED_MODEL_SECONDS = float(os.environ.get("SIMULATED_MODEL_SECONDS", "0"))


def claim(table, job_id, now, worker_id=WORKER_ID):
    """Return "claimed", "done" or "busy"."""
    try:
        table.update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET #s = :running, lease_until = :lease, worker_id = :w",
            ConditionExpression="attribute_exists(job_id) AND (#s = :queued OR (#s = :running AND lease_until < :now))",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":running": "RUNNING",
                ":queued": "QUEUED",
                ":lease": now + LEASE_SECONDS,
                ":now": now,
                ":w": worker_id,
            },
        )
        return "claimed"
    except ClientError as err:
        if err.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
    item = table.get_item(Key={"job_id": job_id}).get("Item")
    return "done" if item and item.get("status") == "DONE" else "busy"


def summary_exists(s3, bucket, job_id):
    try:
        s3.head_object(Bucket=bucket, Key=f"summaries/{job_id}.txt")
        return True
    except ClientError as err:
        if err.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


def process(body, table, s3, bucket, now=None, summarizer=summarize, idempotent=None):
    """Handle one message body. Return True when the message can be deleted."""
    idempotent = IDEMPOTENT if idempotent is None else idempotent
    job_id = json.loads(body)["job_id"]
    state = claim(table, job_id, int(now or time.time())) if idempotent else "claimed"
    if state == "done":
        log.info("job %s already done, skipping", job_id)
        return True
    if state == "busy":
        log.info("job %s held by another worker, leaving message", job_id)
        return False

    if idempotent and summary_exists(s3, bucket, job_id):
        log.info("job %s has a summary from an earlier attempt, no model call", job_id)
        result = {"input_tokens": 0, "output_tokens": 0, "model": "reused"}
    else:
        text = s3.get_object(Bucket=bucket, Key=f"uploads/{job_id}.txt")["Body"].read().decode("utf-8", "replace")
        if SIMULATED_MODEL_SECONDS:
            time.sleep(SIMULATED_MODEL_SECONDS)
        result = summarizer(text)
        table.update_item(Key={"job_id": job_id}, UpdateExpression="ADD model_calls :one", ExpressionAttributeValues={":one": 1})
        s3.put_object(Bucket=bucket, Key=f"summaries/{job_id}.txt", Body=result["summary"].encode("utf-8"))
        if PAUSE_BEFORE_DONE:
            log.info("job %s: model called, pausing %s s before DONE (lab window)", job_id, PAUSE_BEFORE_DONE)
            time.sleep(PAUSE_BEFORE_DONE)

    table.update_item(
        Key={"job_id": job_id},
        UpdateExpression="SET #s = :done, finished_at = :t, model = :m, input_tokens = :i, output_tokens = :o, model_calls = if_not_exists(model_calls, :zero)",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={
            ":done": "DONE",
            ":t": int(time.time()),
            ":m": result["model"],
            ":i": result["input_tokens"],
            ":o": result["output_tokens"],
            ":zero": 0,
        },
    )
    log.info("job %s done (%s, in=%s out=%s)", job_id, result["model"], result["input_tokens"], result["output_tokens"])
    return True


def main():
    queue_url = os.environ["QUEUE_URL"]
    bucket = os.environ["BUCKET_NAME"]
    sqs = boto3.client("sqs")
    s3 = boto3.client("s3")
    table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    log.info("worker %s version %s polling %s", WORKER_ID, os.environ.get("WORKER_VERSION", "dev"), queue_url)
    while True:
        messages = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=1, WaitTimeSeconds=20,
                                       MessageSystemAttributeNames=["AWSTraceHeader", "SentTimestamp"]).get("Messages", [])
        for message in messages:
            attrs = message.get("Attributes", {})
            waited = time.time() - int(attrs.get("SentTimestamp", time.time() * 1000)) / 1000
            # The trace ID the ingest Lambda's request carried; logging it lets you join worker logs to the trace (14.3).
            log.info("job %s received trace=%s queued_for=%.1fs", json.loads(message["Body"]).get("job_id"),
                     attrs.get("AWSTraceHeader", "-"), waited)
            try:
                if process(message["Body"], table, s3, bucket):
                    sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])
            except Exception:
                log.exception("job failed; the message returns to the queue after its visibility timeout")


if __name__ == "__main__":
    main()
