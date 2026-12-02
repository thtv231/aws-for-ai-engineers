# Lesson 6.6: empty the bucket and delete the stack (bucket, rule, log group, log policy).
# Usage:  ./labs/ch06-s3/teardown.ps1 [-Stack brief-uploads]
param([string]$Stack = "brief-uploads", [string]$Region = "us-east-1")
$bucket = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='Bucket'].OutputValue" --output text 2>$null
if ($bucket) { aws s3 rm "s3://$bucket" --recursive --region $Region | Out-Null }
& "$PSScriptRoot/../ch03-template/teardown.ps1" -Stack $Stack -Region $Region
