"""Lesson 11.3: send N documents at once, then watch the queue, the worker tasks and the finished jobs every 15 s
until everything is done and the service has scaled back to 0 tasks.

    python labs/ch11-scale/load.py [--stack brief] [--count 500] [--threads 16]

Set SimulatedModelSeconds first (labs/set-params.ps1 SimulatedModelSeconds=3): the offline summarizer takes
milliseconds, so without a stand-in for model latency one task would drain the queue before scaling mattered.
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _aws import outputs, session, submit  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--stack", default="brief")
p.add_argument("--count", type=int, default=500)
p.add_argument("--threads", type=int, default=16)
p.add_argument("--max-minutes", type=int, default=40)
a = p.parse_args()

sess = session()
out = outputs(sess, a.stack)
sqs, ecs = sess.client("sqs"), sess.client("ecs")
TOPICS = ["queues", "containers", "autoscaling", "alarms", "retries", "storage", "budgets", "tokens"]


def doc(i):
    t = TOPICS[i % len(TOPICS)]
    return (f"Document {i} is about {t}. Brief summarizes each upload once. The queue holds work until a worker is free. "
            f"More waiting work means more workers. Less waiting work means fewer workers. Idle means zero.")


t0 = time.time()
with ThreadPoolExecutor(a.threads) as pool:
    ids = list(pool.map(lambda i: submit(out["ApiUrl"], doc(i), user=f"load{i % 5}"), range(a.count)))
print(f"{time.time() - t0:5.0f}s  sent {len(ids)} documents ({a.threads} at a time)")
print("  time  waiting  in-flight  tasks(desired/running)  done   (SQS counts are approximate)")


def done_count():
    """How many of the jobs sent above are DONE (reads only those keys, 100 at a time)."""
    n, db = 0, sess.resource("dynamodb")
    for k in range(0, len(ids), 100):
        req = {out["TableName"]: {"Keys": [{"job_id": j} for j in ids[k:k + 100]], "ProjectionExpression": "#s",
                                  "ExpressionAttributeNames": {"#s": "status"}}}
        while req:
            r = db.batch_get_item(RequestItems=req)
            n += sum(1 for it in r["Responses"].get(out["TableName"], []) if it.get("status") == "DONE")
            req = r.get("UnprocessedKeys") or None
    return n


peak, all_done_at = 0, None
while time.time() - t0 < a.max_minutes * 60:
    q = sqs.get_queue_attributes(QueueUrl=out["QueueUrl"], AttributeNames=["ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"])["Attributes"]
    svc = ecs.describe_services(cluster=out["ClusterName"], services=[out["ServiceName"]])["services"][0]
    done = done_count()
    peak = max(peak, svc["runningCount"])
    print(f"{time.time() - t0:5.0f}s  {q['ApproximateNumberOfMessages']:>7}  {q['ApproximateNumberOfMessagesNotVisible']:>9}"
          f"  {svc['desiredCount']:>10} / {svc['runningCount']:<10}  {done:>4}", flush=True)
    if done >= a.count and all_done_at is None:
        all_done_at = time.time() - t0
    if all_done_at and svc["desiredCount"] == 0 and svc["runningCount"] == 0:
        break
    time.sleep(15)
print(f"all {a.count} done after {all_done_at:.0f} s; peak {peak} tasks; back to 0 tasks after {time.time() - t0:.0f} s")
