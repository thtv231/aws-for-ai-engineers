"""Lesson 14.3: follow one job through Brief: the worker's log line carries a trace ID (SQS hands it over as
AWSTraceHeader), and X-Ray shows the same trace from the ingest Lambda that queued the job.

    python labs/ch14-ops/trace.py [--stack brief]
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _aws import outputs, session, submit  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--stack", default="brief")
a = p.parse_args()
sess = session()
out = outputs(sess, a.stack)
table = sess.resource("dynamodb").Table(out["TableName"])
xray, logs, cfn = sess.client("xray"), sess.client("logs"), sess.client("cloudformation")

start = datetime.now(timezone.utc) - timedelta(minutes=1)
job_id = submit(out["ApiUrl"], "Traces follow one request across services. Logs say what each part did. "
                               "Metrics count it all. A trace ID joins them.")
print(f"job {job_id} uploaded; waiting for DONE...")
while table.get_item(Key={"job_id": job_id}, ConsistentRead=True).get("Item", {}).get("status") != "DONE":
    time.sleep(3)
print("DONE. Logs and traces arrive a little later; waiting for them...")

# 1. The worker's log lines for this job; the 'received' line carries the trace ID that SQS handed over.
worker_group = cfn.describe_stack_resource(StackName=a.stack, LogicalResourceId="WorkerLogGroup")["StackResourceDetail"]["PhysicalResourceId"]
root, ev = None, []
for _ in range(24):  # CloudWatch Logs can take a minute or two to show new lines
    ev = logs.filter_log_events(logGroupName=worker_group, filterPattern=f'"{job_id}"', startTime=int(start.timestamp() * 1000))["events"]
    for e in ev:
        m = re.search(r"Root=(1-[0-9a-f]{8}-[0-9a-f]{24})", e["message"])
        root = root or (m and m.group(1))
    if root:
        break
    time.sleep(5)
print("\nworker log lines for this job:")
for e in ev:
    print("  " + e["message"].split(" INFO ", 1)[-1].strip()[:150])
if not root:
    sys.exit("\nno trace ID in the worker log (the request was not sampled, or the log has not arrived yet): run again")

# 2. The same trace ID in X-Ray: the ingest Lambda that sent the message, segment by segment.
fns = {cfn.describe_stack_resource(StackName=a.stack, LogicalResourceId=x)["StackResourceDetail"]["PhysicalResourceId"]: x
       for x in ("ApiFunction", "IngestFunction")}
print(f"\nX-Ray trace {root}:")
segs = []
for _ in range(12):  # X-Ray indexes a trace some seconds after it ends
    traces = xray.batch_get_traces(TraceIds=[root])["Traces"]
    segs = [json.loads(s["Document"]) for t in traces for s in t["Segments"]]
    if segs:
        break
    time.sleep(5)
for seg in sorted(segs, key=lambda d: d["start_time"]):
    name = fns.get(seg["name"], seg["name"])
    ms = f"{1000 * (seg['end_time'] - seg['start_time']):7.0f} ms" if "end_time" in seg else "  (still open)"
    print(f"  {name:<16} {seg.get('origin', ''):<22} {ms}")
if not segs:
    print("  not indexed yet: run again in a minute")
