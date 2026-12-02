# Lesson 8.4: deploy Brief v2 (HTTP API + two Lambda functions + bucket + table). No image to build.
# Usage:  ./labs/ch08-serverless/deploy.ps1 [-Stack brief-v2] [-Summarizer extractive|bedrock]
param([string]$Stack = "brief-v2", [string]$Summarizer = "extractive", [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$t0 = Get-Date
aws cloudformation deploy --region $Region --stack-name $Stack --template-file "$PSScriptRoot/brief-v2.yaml" `
    --capabilities CAPABILITY_IAM --parameter-overrides Summarizer=$Summarizer --tags project=brief
Write-Host ("Ready in {0:N0} s." -f ((Get-Date) - $t0).TotalSeconds)
aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs" --output table
