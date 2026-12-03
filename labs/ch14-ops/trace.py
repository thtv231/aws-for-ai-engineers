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
print("DONE. X-Ray needs a few seconds to index the trace.")
time.sleep(20)

# 1. The worker's log lines for this job; the 'received' line carries the trace ID that SQS handed over.
worker_group = cfn.describe_stack_resource(StackName=a.stack, LogicalResourceId="WorkerLogGroup")["StackResourceDetail"]["PhysicalResourceId"]
ev = logs.filter_log_events(logGroupName=worker_group, filterPattern=f'"{job_id}"', startTime=int(start.timestamp() * 1000))["events"]
print("\nworker log lines for this job:")
root = None
for e in ev:
    msg = e["message"].split(" INFO ", 1)[-1].strip()
    print("  " + msg[:150])
    m = re.search(r"Root=(1-[0-9a-f]{8}-[0-9a-f]{24})", msg)
    root = root or (m and m.group(1))
if not root:
    sys.exit("\nno trace ID in the worker log (the request was not sampled, or the log has not arrived yet): run again")

# 2. The same trace ID in X-Ray: the ingest Lambda that sent the message, segment by segment.
fns = {cfn.describe_stack_resource(StackName=a.stack, LogicalResourceId=x)["StackResourceDetail"]["PhysicalResourceId"]: x
       for x in ("ApiFunction", "IngestFunction")}
print(f"\nX-Ray trace {root}:")
traces = xray.batch_get_traces(TraceIds=[root])["Traces"]
segs = [json.loads(s["Document"]) for t in traces for s in t["Segments"]]
for seg in sorted(segs, key=lambda d: d["start_time"]):
    name = fns.get(seg["name"], seg["name"])
    ms = f"{1000 * (seg['end_time'] - seg['start_time']):7.0f} ms" if "end_time" in seg else "  (still open)"
    print(f"  {name:<16} {seg.get('origin', ''):<22} {ms}")
if not segs:
    print("  not indexed yet: run again in a minute")
