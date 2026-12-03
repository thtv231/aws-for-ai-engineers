# Build the worker image, push it to ECR, deploy the Brief stack.
# Usage:  ./scripts/deploy.ps1 [-Stack brief] [-Summarizer bedrock|extractive] [-CfnRoleArn <role CloudFormation acts as>]
# Runs on Windows PowerShell 5.1 and on PowerShell 7 (the GitHub Actions runner in lesson 12.3).
param(
    [string]$Stack = "brief",
    [string]$Summarizer = "bedrock",
    [string]$Region = "us-east-1",
    [string[]]$Params = @(),  # extra stack parameters, e.g. -Params PauseBeforeDone=45,Idempotent=false
    [string]$CfnRoleArn = ""   # lesson 12.3: CloudFormation creates the resources with this role, not with the caller's
)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$account = aws sts get-caller-identity --query Account --output text
$repo = "$Stack-worker"
$registry = "$account.dkr.ecr.$Region.amazonaws.com"
$tag = (Get-Date -Format "yyyyMMdd-HHmmss")
$image = "$registry/${repo}:$tag"

# 1. ECR repository (created once)
$found = aws ecr describe-repositories --region $Region --query "repositories[?repositoryName=='$repo'].repositoryName" --output text
if (-not $found) {
    aws ecr create-repository --repository-name $repo --region $Region --image-scanning-configuration scanOnPush=true | Out-Null
}

# 2. Build and push the worker image
if ($PSVersionTable.PSVersion.Major -ge 7) {
    aws ecr get-login-password --region $Region | docker login --username AWS --password-stdin $registry
} else {
    # cmd /c keeps the password pipe byte-exact (Windows PowerShell 5.1 re-encodes pipes to native programs)
    cmd /c "aws ecr get-login-password --region $Region | docker login --username AWS --password-stdin $registry"
}
if ($LASTEXITCODE -ne 0) { throw "docker login to ECR failed" }
# docker writes progress to stderr; with "Stop", Windows PowerShell 5.1 turns that into an error whenever
# stderr is redirected, so these two calls run with "Continue" and are checked by their exit codes instead.
$ErrorActionPreference = "Continue"
docker build --platform linux/amd64 --build-arg VERSION=$tag -t $image "$root/worker"
if ($LASTEXITCODE -ne 0) { throw "docker build failed" }
docker push $image
if ($LASTEXITCODE -ne 0) { throw "docker push failed" }
$ErrorActionPreference = "Stop"

# 3. Deploy (creates or updates the stack through a change set)
$roleArg = @()
if ($CfnRoleArn) { $roleArg = @("--role-arn", $CfnRoleArn) }
aws cloudformation deploy --region $Region --stack-name $Stack @roleArg `
    --template-file "$root/infra/brief.yaml" `
    --capabilities CAPABILITY_IAM `
    --parameter-overrides WorkerImageUri=$image Summarizer=$Summarizer @Params `
    --tags project=brief
if ($LASTEXITCODE -ne 0) { throw "deploy failed" }

aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs" --output table
