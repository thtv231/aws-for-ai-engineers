"""Lesson 10.5: kill the worker task mid-job and count model calls.

    python labs/ch10-retry/kill.py [--stack brief]

Sends one document, waits until the worker has called the model (model_calls >= 1) but has not marked the job DONE,
stops that ECS task, then waits for the retry to finish and prints how many model calls the job cost.
Run once with Idempotent=false and once with Idempotent=true (labs/set-params.ps1); see README.md.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _aws import outputs, session, submit  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--stack", default="brief")
a = p.parse_args()
sess = session()
out = outputs(sess, a.stack)
table = sess.resource("dynamodb").Table(out["TableName"])
ecs = sess.client("ecs")
params = {x["ParameterKey"]: x["ParameterValue"] for x in sess.client("cloudformation").describe_stacks(StackName=a.stack)["Stacks"][0]["Parameters"]}
print(f"worker settings: Idempotent={params['Idempotent']}  PauseBeforeDone={params['PauseBeforeDone']} s  "
      f"VisibilityTimeout={params['VisibilityTimeout']} s  LeaseSeconds={params['LeaseSeconds']} s")

t0 = time.time()
job_id = submit(out["ApiUrl"], "Retries are normal in distributed systems. A worker can die after the model answered "
                               "and before it saved the result. The retry must not pay for the same answer twice.")
print(f"{time.time() - t0:6.0f}s  job {job_id} uploaded")


def job():
    return table.get_item(Key={"job_id": job_id}, ConsistentRead=True).get("Item", {})


last = None
while True:
    j = job()
    if j.get("status") == "DONE":
        sys.exit(f"{time.time() - t0:6.0f}s  the job finished before we could stop the worker: "
                 f"set PauseBeforeDone=60 first (labs/set-params.ps1, see README.md)")
    if int(j.get("model_calls", 0)) >= 1:
        break
    if j.get("status") != last:
        print(f"{time.time() - t0:6.0f}s  status {j.get('status')}")
        last = j.get("status")
    time.sleep(2)
print(f"{time.time() - t0:6.0f}s  model called once (model_calls = 1), job not DONE yet")

tasks = ecs.list_tasks(cluster=out["ClusterName"], serviceName=out["ServiceName"], desiredStatus="RUNNING")["taskArns"]
for t in tasks:
    ecs.stop_task(cluster=out["ClusterName"], task=t, reason="lesson 10.5: killed mid-job")
print(f"{time.time() - t0:6.0f}s  stopped {len(tasks)} worker task(s) -> the message returns after the visibility timeout")

last = None
while job().get("status") != "DONE":
    j = job()
    state = (j.get("status"), int(j.get("model_calls", 0)))
    if state != last:
        print(f"{time.time() - t0:6.0f}s  status {state[0]}, model_calls {state[1]}")
        last = state
    time.sleep(3)
j = job()
print(f"{time.time() - t0:6.0f}s  DONE  model={j.get('model')}  model_calls={int(j['model_calls'])}")
