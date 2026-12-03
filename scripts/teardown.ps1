# Delete everything Brief created: empty the bucket, delete the stack, delete the ECR repository.
# Usage:  ./scripts/teardown.ps1 [-Stack brief]
param(
    [string]$Stack = "brief",
    [string]$Region = "us-east-1"
)
$ErrorActionPreference = "Continue"   # keep going if a piece is already gone
$account = aws sts get-caller-identity --query Account --output text
if (-not $account -or $LASTEXITCODE -ne 0) { Write-Error "aws CLI not found or not signed in (aws login); nothing was deleted"; exit 1 }
$bucket = "$Stack-$account-docs"

# A bucket must be empty before CloudFormation can delete it
aws s3 rm "s3://$bucket" --recursive --region $Region 2>$null

aws cloudformation delete-stack --region $Region --stack-name $Stack
aws cloudformation wait stack-delete-complete --region $Region --stack-name $Stack
if ($LASTEXITCODE -ne 0) { Write-Error "stack $Stack is not deleted yet; check its events in the console"; exit 1 }
aws ecr delete-repository --region $Region --repository-name "$Stack-worker" --force 2>$null | Out-Null

Write-Host "Deleted stack $Stack, bucket $bucket and repository $Stack-worker."
Write-Host "Left on purpose: CloudWatch log groups of the Lambda functions (cents; delete in the console if you like)."
