# Lesson 8.4: empty the bucket and delete the Brief v2 stack. The Lambda log groups stay (cents); -Logs deletes them too.
# Usage:  ./labs/ch08-serverless/teardown.ps1 [-Stack brief-v2] [-Logs]
param([string]$Stack = "brief-v2", [switch]$Logs, [string]$Region = "us-east-1")
$bucket = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='BucketName'].OutputValue" --output text 2>$null
$fns = aws cloudformation describe-stack-resources --region $Region --stack-name $Stack --query "StackResources[?ResourceType=='AWS::Lambda::Function'].PhysicalResourceId" --output text 2>$null
if ($bucket) { aws s3 rm "s3://$bucket" --recursive --region $Region | Out-Null }
& "$PSScriptRoot/../ch03-template/teardown.ps1" -Stack $Stack -Region $Region
if ($Logs -and $fns) { foreach ($f in ($fns -split "\s+")) { aws logs delete-log-group --region $Region --log-group-name "/aws/lambda/$f" 2>$null }; Write-Host "Deleted the Lambda log groups." }
