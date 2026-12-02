# Lesson 6.6: create the uploads bucket stack.
# Usage:  ./labs/ch06-s3/deploy.ps1 [-Stack brief-uploads]
param([string]$Stack = "brief-uploads", [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$t0 = Get-Date
aws cloudformation deploy --region $Region --stack-name $Stack --template-file "$PSScriptRoot/uploads.yaml" --tags project=brief | Out-Null
Write-Host ("Stack $Stack ready in {0:N0} s." -f ((Get-Date) - $t0).TotalSeconds)
aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs" --output table
