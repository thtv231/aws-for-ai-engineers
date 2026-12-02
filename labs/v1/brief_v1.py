"""Brief v1: the whole app on one machine (chapters 2-5).

One process, standard library only (plus boto3 when it calls Bedrock or S3):
    POST /jobs        body = the document text   -> summarizes it now, saves both, returns the job
    GET  /jobs/<id>   the job and its summary
    GET  /health      "ok"
Documents and summaries go to DATA_DIR on the machine's own disk, or to S3 when BUCKET is set (lesson 5.7).
When API_KEY_PARAM names a Parameter Store SecureString, POST /jobs needs that value in the X-Api-Key header (lesson 5.7).
Every request writes one JSON log line to stdout and to LOG_FILE (chapter 4 ships it to CloudWatch).
A summarizer failure (for example Bedrock AccessDenied) answers 502, so a 5xx alarm can see it.

    SUMMARIZER=extractive python3 brief_v1.py          # free, offline
    SUMMARIZER=bedrock    python3 brief_v1.py          # Amazon Nova Micro through Bedrock
"""
import json
import os
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import summarize  # noqa: E402

PORT = int(os.environ.get("PORT", "8080"))
DATA_DIR = Path(os.environ.get("DATA_DIR", "/var/lib/brief"))
LOG_FILE = os.environ.get("LOG_FILE", "/var/log/brief/app.log")
BUCKET = os.environ.get("BUCKET", "")
API_KEY_PARAM = os.environ.get("API_KEY_PARAM", "")
API_KEY = None
MAX_BYTES = 1_000_000


class Store:
    """Local disk by default; S3 when BUCKET is set."""

    def __init__(self):
        if BUCKET:
            import boto3

            self.s3 = boto3.client("s3")
        else:
            DATA_DIR.mkdir(parents=True, exist_ok=True)

    def put(self, key, text):
        if BUCKET:
            self.s3.put_object(Bucket=BUCKET, Key=key, Body=text.encode("utf-8"))
        else:
            path = DATA_DIR / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def get(self, key):
        try:
            if BUCKET:
                return self.s3.get_object(Bucket=BUCKET, Key=key)["Body"].read().decode("utf-8")
            return (DATA_DIR / key).read_text(encoding="utf-8")
        except Exception:
            return None


STORE = None


def log(record):
    line = json.dumps(record)
    print(line, flush=True)
    try:
        Path(LOG_FILE).parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # we write our own JSON log line instead
        pass

    def reply(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        return status

    def handle_one(self):
        if self.command == "GET" and self.path == "/health":
            return self.reply(200, {"status": "ok"})
        if self.command == "POST" and self.path == "/jobs":
            if API_KEY and self.headers.get("X-Api-Key") != API_KEY:
                return self.reply(401, {"error": "missing or wrong X-Api-Key"})
            size = int(self.headers.get("Content-Length", "0"))
            if size == 0 or size > MAX_BYTES:
                return self.reply(400, {"error": f"send 1 to {MAX_BYTES} bytes of text"})
            text = self.rfile.read(size).decode("utf-8", errors="replace")
            job_id = uuid.uuid4().hex
            STORE.put(f"uploads/{job_id}.txt", text)
            try:
                result = summarize.summarize(text)
            except Exception as err:  # e.g. Bedrock AccessDenied or throttling
                self.error = f"{type(err).__name__}: {err}"[:300]
                return self.reply(502, {"job_id": job_id, "error": "summarizer failed"})
            STORE.put(f"summaries/{job_id}.txt", result["summary"])
            job = {"job_id": job_id, "status": "DONE", "chars": len(text), **result}
            STORE.put(f"jobs/{job_id}.json", json.dumps(job))
            return self.reply(201, job)
        if self.command == "GET" and self.path.startswith("/jobs/"):
            job = STORE.get(f"jobs/{self.path.split('/')[2]}.json")
            return self.reply(200, json.loads(job)) if job else self.reply(404, {"error": "no such job"})
        return self.reply(404, {"error": "not found"})

    def run(self):
        started, self.error = time.time(), None
        status = self.handle_one()
        record = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "method": self.command, "path": self.path,
                  "status": status, "ms": round((time.time() - started) * 1000)}
        if self.error:
            record["error"] = self.error
        log(record)

    do_GET = do_POST = run


def main():
    global STORE, API_KEY
    STORE = Store()
    if API_KEY_PARAM:  # read once at start, through the instance role: no key in code, env or disk
        import boto3

        API_KEY = boto3.client("ssm").get_parameter(Name=API_KEY_PARAM, WithDecryption=True)["Parameter"]["Value"]
    mode = os.environ.get("SUMMARIZER", "bedrock")
    log({"event": "start", "port": PORT, "summarizer": mode, "store": f"s3://{BUCKET}" if BUCKET else str(DATA_DIR),
         "api_key": f"from {API_KEY_PARAM}" if API_KEY_PARAM else "off"})
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
