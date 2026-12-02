"""Lesson 14.3: follow one job through Brief: X-Ray segments of the two Lambda functions, then the worker's log line
that carries the same trace ID (SQS hands it over as AWSTraceHeader).

    python labs/ch14-ops/trace.py [--stack brief]
"""
import argparse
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
print("DONE. X-Ray needs a few seconds to index the traces.")
time.sleep(20)

fns = {cfn.describe_stack_resource(StackName=a.stack, LogicalResourceId=x)["StackResourceDetail"]["PhysicalResourceId"]: x
       for x in ("ApiFunction", "IngestFunction")}
summaries = xray.get_trace_summaries(StartTime=start, EndTime=datetime.now(timezone.utc))["TraceSummaries"]
ids = [s["Id"] for s in summaries]
print(f"\n{len(ids)} traces in the last minutes (one per Lambda invocation that X-Ray sampled):")
import json  # noqa: E402
for t in xray.batch_get_traces(TraceIds=ids[:5])["Traces"] if ids else []:
    for seg in sorted((json.loads(s["Document"]) for s in t["Segments"]), key=lambda d: d["start_time"]):
        name = fns.get(seg["name"], seg["name"])
        print(f"  trace {t['Id']}  {name:<16} {seg.get('origin', ''):<22} {1000 * (seg['end_time'] - seg['start_time']):7.0f} ms")

worker_group = cfn.describe_stack_resource(StackName=a.stack, LogicalResourceId="WorkerLogGroup")["StackResourceDetail"]["PhysicalResourceId"]
ev = logs.filter_log_events(logGroupName=worker_group, filterPattern=f'"{job_id}"', startTime=int(start.timestamp() * 1000))["events"]
print("\nworker log lines for this job (the 'received' line carries the trace ID):")
for e in ev:
    print("  " + e["message"].split(" INFO ", 1)[-1].strip()[:150])
