"""Send one document to a deployed Brief and wait for its summary.

Usage:  python scripts/demo.py <ApiUrl> [file.txt]
Uses only the standard library, so it runs anywhere Python 3.9+ runs.
"""
import json
import sys
import time
import urllib.request

SAMPLE = (
    "Cloud providers rent computers by the second. "
    "A queue lets slow work happen later without making users wait. "
    "Workers read messages from the queue and write results to storage. "
    "Retries are normal, so every worker must be safe to run twice. "
    "Billing follows usage, which is why idle resources should be deleted."
)


def call(method, url, data=None, headers=None):
    request = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    with urllib.request.urlopen(request) as response:
        body = response.read()
        return json.loads(body) if body else None


def main():
    api = sys.argv[1].rstrip("/")
    text = open(sys.argv[2], encoding="utf-8").read() if len(sys.argv) > 2 else SAMPLE

    job = call("POST", f"{api}/jobs", headers={"x-user": "demo"})
    print("job", job["job_id"])
    call("PUT", job["upload_url"], data=text.encode("utf-8"))
    print("uploaded", len(text), "characters")

    started = time.time()
    while True:
        status = call("GET", f"{api}/jobs/{job['job_id']}")
        print(f"{time.time() - started:5.0f}s  {status['status']}")
        if status["status"] == "DONE":
            break
        time.sleep(10)
    summary = urllib.request.urlopen(status["summary_url"]).read().decode("utf-8")
    print("\nmodel:", status["model"], "| tokens in/out:", status["input_tokens"], "/", status["output_tokens"])
    print("summary:", summary)


if __name__ == "__main__":
    main()
