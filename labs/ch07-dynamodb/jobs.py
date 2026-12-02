"""Lesson 7.4: fill the jobs table and run Brief's two access patterns, printing what each read cost.

    python labs/ch07-dynamodb/jobs.py <table> seed            # 3 users, 12 jobs
    python labs/ch07-dynamodb/jobs.py <table> get <job_id>    # pattern 1: one job by id
    python labs/ch07-dynamodb/jobs.py <table> recent u2 [3]   # pattern 2: a user's newest jobs, through the index
    python labs/ch07-dynamodb/jobs.py <table> scan-way u2     # the slow way: read the whole table, filter after
"""
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import boto3


def session():
    try:
        s = boto3.Session(region_name="us-east-1")
        s.get_credentials().get_frozen_credentials()
        return s
    except Exception:  # an `aws login` session needs botocore[crt]; borrow the CLI's credentials instead
        c = json.loads(subprocess.run([shutil.which("aws") or "aws", "configure", "export-credentials"],
                                      capture_output=True, text=True, check=True).stdout)
        return boto3.Session(aws_access_key_id=c["AccessKeyId"], aws_secret_access_key=c["SecretAccessKey"],
                             aws_session_token=c.get("SessionToken"), region_name="us-east-1")


table_name, cmd, *rest = sys.argv[1:]
table = session().resource("dynamodb").Table(table_name)

if cmd == "seed":
    start = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    with table.batch_writer() as w:
        for i in range(12):
            w.put_item(Item={"job_id": f"j{i + 1:02d}", "user_id": f"u{i % 3 + 1}",
                             "created": (start + timedelta(minutes=17 * i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "status": "DONE" if i < 10 else "QUEUED", "chars": 300 + 25 * i,
                             "summary": "..." * 20})
    print("wrote 12 jobs for users u1, u2, u3")
elif cmd == "get":
    r = table.get_item(Key={"job_id": rest[0]}, ReturnConsumedCapacity="TOTAL")
    item = r.get("Item", {})
    print({k: item[k] for k in ("job_id", "user_id", "created", "status") if k in item})
    print(f"read cost: {r['ConsumedCapacity']['CapacityUnits']} read units (1 item, by key)")
elif cmd == "recent":
    n = int(rest[1]) if len(rest) > 1 else 3
    r = table.query(IndexName="by-user", KeyConditionExpression="user_id = :u", ExpressionAttributeValues={":u": rest[0]},
                    ScanIndexForward=False, Limit=n, ReturnConsumedCapacity="TOTAL")
    for it in r["Items"]:
        print(f"  {it['created']}  {it['job_id']}  {it['status']}")
    print(f"read cost: {r['ConsumedCapacity']['CapacityUnits']} read units, {r['ScannedCount']} items read")
elif cmd == "scan-way":
    r = table.scan(FilterExpression="user_id = :u", ExpressionAttributeValues={":u": rest[0]}, ReturnConsumedCapacity="TOTAL")
    print(f"found {r['Count']} of {r['ScannedCount']} items read; read cost: {r['ConsumedCapacity']['CapacityUnits']} read units")
