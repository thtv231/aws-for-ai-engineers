# Lesson 10.5: kill a task mid-job

Deploy the final stack, then shorten the timings so the lab takes minutes instead of ten:

    ./scripts/deploy.ps1 -Summarizer extractive
    ./labs/set-params.ps1 Idempotent=false PauseBeforeDone=60 VisibilityTimeout=90 LeaseSeconds=60
    py labs/ch10-retry/kill.py            # before: model_calls = 2 (the retry paid again)
    ./labs/set-params.ps1 Idempotent=true
    py labs/ch10-retry/kill.py            # after:  model_calls = 1, model = reused
    ./labs/set-params.ps1 Idempotent=true PauseBeforeDone=0 VisibilityTimeout=360 LeaseSeconds=300
    ./scripts/teardown.ps1

With the extractive summarizer the "model call" is free; with Bedrock each extra call is billed tokens.
