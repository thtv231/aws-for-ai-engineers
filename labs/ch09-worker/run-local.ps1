# Lesson 9.5: build the worker image and run it on your own machine first, with no AWS at all:
# the same container summarizes one document read from stdin.
# Usage:  ./labs/ch09-worker/run-local.ps1 [-File doc.txt]
param([string]$File = "")
$ErrorActionPreference = "Continue"   # docker writes progress to stderr; we check $LASTEXITCODE instead
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$t0 = Get-Date
docker build --platform linux/amd64 -t brief-worker:local "$root/worker"
if ($LASTEXITCODE -ne 0) { throw "docker build failed" }
Write-Host ("Built in {0:N1} s. Image size:" -f ((Get-Date) - $t0).TotalSeconds)
docker image ls brief-worker:local --format "{{.Repository}}:{{.Tag}}  {{.Size}}"
$text = if ($File) { Get-Content $File -Raw } else { "Containers package code with everything it needs. The same image runs on a laptop and on Fargate. Build once, test locally, then push. A registry stores the image for AWS to pull." }
Write-Host "Running the container locally (extractive summarizer, no AWS credentials):"
$text | docker run --rm -i -e SUMMARIZER=extractive brief-worker:local python -c "import sys, json, summarize; print(json.dumps(summarize.summarize(sys.stdin.read()), indent=1))"
