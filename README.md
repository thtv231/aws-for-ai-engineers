# AWS for AI Engineers — course repository

**Brief**: an AI document service you build step by step in the course.
Upload a document, a worker summarizes it with a model, and the result is stored and served by an API.

```
client → API Gateway (HTTP API) → Lambda "api" → presigned URL → S3 uploads/
                                                                     │ event
DynamoDB jobs ← Lambda "ingest" ← ───────────────────────────────────┘
      ↑              │
      │              ▼
      └── Fargate worker ← SQS (+ dead-letter queue) → Bedrock (Amazon Nova Micro)
                     │
                     └→ S3 summaries/
```

No NAT gateway and no load balancer: when nobody uploads, the worker scales to **0 tasks**.

## What you need
- An AWS account (see lesson 0.2) and **AWS CLI v2.32 or newer**, signed in with `aws login` — no access keys.
- Docker Desktop, Python 3.12.
- Region: `us-east-1`.

## Run the finished stack (lesson 0.3)
```powershell
./scripts/deploy.ps1 -Stack brief                 # build + push the worker image, deploy the stack
python scripts/demo.py <ApiUrl>                    # send one document, wait for the summary
./scripts/teardown.ps1 -Stack brief                # delete everything
```
New account and Bedrock answers `Operation not allowed`? Your account is still being verified.
Deploy with `-Summarizer extractive` (free, offline) until it is.

Measured on 2026-12-02 (new account, us-east-1): first job ≈ 3.5 minutes from upload to summary,
most of it the worker scaling up from 0 tasks.

## Tests (no AWS account needed)
```powershell
py -3.12 -m venv .venv; .venv/Scripts/pip install boto3 moto[all] cfn-lint pytest
.venv/Scripts/python -m pytest -q tests     # whole flow on moto, Lambda code read from infra/brief.yaml
.venv/Scripts/cfn-lint infra/brief.yaml
```

## Layout
| Path | What |
|---|---|
| `infra/brief.yaml` | the whole stack, Lambda code inline |
| `worker/` | worker container: `worker.py` (idempotent job loop), `summarize.py` (Nova or extractive) |
| `scripts/` | deploy, demo, teardown |
| `tests/` | end-to-end tests on moto |
| `labs/` | one folder per live lesson (`ch01-price` 1.4, `ch03-cli` 3.4, … `ch14-ops` 14.3); each script's docstring says how to run it |

Chapter checkpoints are git tags `chNN-start`.

License: MIT.
