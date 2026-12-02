# Lesson 5.7: empty the bucket, delete the stack, delete the API key parameter.
# Usage:  ./labs/ch05-private/teardown.ps1 [-Stack brief-private]
param([string]$Stack = "brief-private", [string]$Param = "/brief/api-key", [string]$Region = "us-east-1")
$bucket = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='Bucket'].OutputValue" --output text 2>$null
if ($bucket) { aws s3 rm "s3://$bucket" --recursive --region $Region | Out-Null }
& "$PSScriptRoot/../ch03-template/teardown.ps1" -Stack $Stack -Region $Region
aws ssm delete-parameter --region $Region --name $Param 2>$null
Write-Host "Deleted parameter $Param."
