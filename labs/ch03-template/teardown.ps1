# Lesson 3.5: delete the Brief v1 stack: CloudFormation removes every resource it created, in the right order.
# Usage:  ./labs/ch03-template/teardown.ps1 [-Stack brief-v1]
param([string]$Stack = "brief-v1", [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$t0 = Get-Date
aws cloudformation delete-stack --region $Region --stack-name $Stack
aws cloudformation wait stack-delete-complete --region $Region --stack-name $Stack
Write-Host ("Deleted stack $Stack in {0:N0} s." -f ((Get-Date) - $t0).TotalSeconds)
