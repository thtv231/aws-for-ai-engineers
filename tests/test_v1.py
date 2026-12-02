"""Brief v1 (labs/v1) on this machine: start the server with the offline summarizer, call it over HTTP."""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ("Cloud providers rent computers by the second. A queue lets slow work happen later without making users wait. "
       "Workers read messages from the queue and write results to storage. Retries are normal, so every worker must be "
       "safe to run twice. Billing follows usage, which is why idle resources should be deleted.")


def call(method, url, data=None):
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_summarizer_copy_matches_worker():
    assert (ROOT / "labs/v1/summarize.py").read_bytes() == (ROOT / "worker/summarize.py").read_bytes()


def test_v1_over_http(tmp_path):
    env = dict(os.environ, SUMMARIZER="extractive", PORT="18080", DATA_DIR=str(tmp_path / "data"), LOG_FILE=str(tmp_path / "app.log"))
    proc = subprocess.Popen([sys.executable, str(ROOT / "labs/v1/brief_v1.py")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        for _ in range(50):
            try:
                if call("GET", "http://127.0.0.1:18080/health")[0] == 200:
                    break
            except OSError:
                time.sleep(0.1)
        status, job = call("POST", "http://127.0.0.1:18080/jobs", DOC.encode())
        assert status == 201 and job["status"] == "DONE" and job["model"] == "extractive"
        assert job["summary"].count(".") == 3
        status, again = call("GET", f"http://127.0.0.1:18080/jobs/{job['job_id']}")
        assert status == 200 and again["summary"] == job["summary"]
        assert call("GET", "http://127.0.0.1:18080/jobs/nope")[0] == 404
        assert call("POST", "http://127.0.0.1:18080/jobs", b"")[0] == 400
        assert (tmp_path / "data/uploads" / f"{job['job_id']}.txt").read_text() == DOC
        lines = [json.loads(x) for x in (tmp_path / "app.log").read_text().splitlines()]
        assert lines[0]["event"] == "start" and {x.get("status") for x in lines[1:]} == {200, 201, 404, 400}
    finally:
        proc.terminate()


import pytest  # noqa: E402


@pytest.mark.parametrize("rel", ["labs/ch03-template/brief-v1.yaml", "labs/ch04-observe/brief-v1-observe.yaml",
                                 "labs/ch05-private/brief-v1-private.yaml"])
def test_template_embeds_the_same_v1_code(rel):
    """The chapter templates carry brief_v1.py and summarize.py inline: they must match labs/v1."""
    from cfnlint.decode import cfn_yaml
    tpl = cfn_yaml.load(str(ROOT / rel))
    script = tpl["Resources"]["Server"]["Properties"]["UserData"]["Fn::Base64"]["Fn::Sub"]
    parts = script.split("<<'PY'\n")
    assert parts[1].split("\nPY\n")[0] + "\n" == (ROOT / "labs/v1/brief_v1.py").read_text(encoding="utf-8")
    assert parts[2].split("\nPY\n")[0] + "\n" == (ROOT / "labs/v1/summarize.py").read_text(encoding="utf-8")
