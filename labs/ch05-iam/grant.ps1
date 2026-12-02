# Attach one policy file from policies/ to the lab role (inline policy, same name as the file), or the trust policy, or
# the bucket policy. IAM changes take seconds to apply, so it waits 15 s.
# Usage:  ./labs/ch05-iam/grant.ps1 2-list         # role permission
#         ./labs/ch05-iam/grant.ps1 1-trust        # who may assume the role
#         ./labs/ch05-iam/grant.ps1 4-bucket-deny  # bucket policy
param([Parameter(Mandatory)][string]$Name, [switch]$Remove)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot/_common.ps1"
if ($Remove) {
    aws iam delete-role-policy --role-name $Role --policy-name $Name
    Write-Host "Removed $Name from $Role."
} elseif ($Name -like "*trust*") {
    aws iam update-assume-role-policy --role-name $Role --policy-document (Get-Policy $Name)
    Write-Host "Trust policy of $Role is now $Name."
} elseif ($Name -like "*bucket*") {
    aws s3api put-bucket-policy --bucket $Bucket --policy (Get-Policy $Name)
    Write-Host "Bucket policy is now $Name."
} else {
    aws iam put-role-policy --role-name $Role --policy-name $Name --policy-document (Get-Policy $Name)
    Write-Host "Attached $Name to $Role."
}
Start-Sleep -Seconds 15   # IAM changes are eventually consistent
