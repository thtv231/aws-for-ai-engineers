# Delete the lab bucket (and its objects), the table and the role with its inline policies.
# Usage:  ./labs/ch05-iam/teardown.ps1
$ErrorActionPreference = "Continue"
. "$PSScriptRoot/_common.ps1"
aws s3api delete-bucket-policy --bucket $Bucket 2>$null
aws s3 rm "s3://$Bucket" --recursive --region $Region 2>$null | Out-Null
aws s3api delete-bucket --bucket $Bucket --region $Region 2>$null
aws dynamodb delete-table --region $Region --table-name $Table --query TableDescription.TableStatus --output text 2>$null | Out-Null
$names = aws iam list-role-policies --role-name $Role --query PolicyNames --output text 2>$null
if ($names) { foreach ($n in ($names -split "\s+")) { aws iam delete-role-policy --role-name $Role --policy-name $n } }
aws iam delete-role --role-name $Role 2>$null
Write-Host "Deleted bucket, table $Table and role $Role."
