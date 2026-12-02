# Lesson 5.3: a bucket with one document, a jobs table with a "by-user" index, and a role nobody can use yet.
# The role trusts only EC2 (like an instance role), so assuming it from your laptop fails: error 1.
# Usage:  ./labs/ch05-iam/setup.ps1
$ErrorActionPreference = "Stop"
. "$PSScriptRoot/_common.ps1"
aws s3api create-bucket --bucket $Bucket --region $Region | Out-Null
"Brief keeps every uploaded document." | Set-Content -NoNewline "$env:TEMP/doc.txt"
aws s3 cp "$env:TEMP/doc.txt" "s3://$Bucket/uploads/doc.txt" --region $Region | Out-Null
aws s3 cp "$env:TEMP/doc.txt" "s3://$Bucket/summaries/doc.txt" --region $Region | Out-Null
aws dynamodb create-table --region $Region --table-name $Table --billing-mode PAY_PER_REQUEST `
    --attribute-definitions AttributeName=job_id,AttributeType=S AttributeName=user_id,AttributeType=S AttributeName=created,AttributeType=S `
    --key-schema AttributeName=job_id,KeyType=HASH `
    --global-secondary-indexes "IndexName=by-user,KeySchema=[{AttributeName=user_id,KeyType=HASH},{AttributeName=created,KeyType=RANGE}],Projection={ProjectionType=ALL}" | Out-Null
$trust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$file = New-TemporaryFile; [IO.File]::WriteAllText($file, $trust)
aws iam create-role --role-name $Role --assume-role-policy-document "file://$file" --query Role.RoleName --output text | Out-Null
aws dynamodb wait table-exists --region $Region --table-name $Table
aws dynamodb put-item --region $Region --table-name $Table --item '{\"job_id\":{\"S\":\"j1\"},\"user_id\":{\"S\":\"u7\"},\"created\":{\"S\":\"2026-12-02T10:00\"}}'
Write-Host "Ready: bucket brief-iam-lab-<account>, table $Table (index by-user), role $Role (trusts EC2 only)."
