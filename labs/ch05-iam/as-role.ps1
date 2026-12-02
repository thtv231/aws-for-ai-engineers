# Run one AWS CLI command AS the lab role: assume it, run the command with the temporary keys, print the result or error.
# The keys stay in this script's process and are never printed.
# Usage:  ./labs/ch05-iam/as-role.ps1 s3 ls s3://brief-iam-lab-<account>
. "$PSScriptRoot/_common.ps1"
function Show($lines) { $lines | ForEach-Object { "$_" } | Where-Object { $_.Trim() -and $_ -ne "System.Management.Automation.RemoteException" } }
foreach ($try in 1, 2) {   # IAM is eventually consistent: a trust change can take seconds to apply
    $creds = aws sts assume-role --role-arn "arn:aws:iam::${Account}:role/$Role" --role-session-name lab `
        --query "Credentials.[AccessKeyId,SecretAccessKey,SessionToken]" --output text 2>&1
    if ($LASTEXITCODE -eq 0) { break }
    if ($try -eq 1) { Start-Sleep -Seconds 5 }
}
if ($LASTEXITCODE -ne 0) { Show $creds; exit 1 }
$k = "$creds" -split "\s+"
$saved = @($env:AWS_ACCESS_KEY_ID, $env:AWS_SECRET_ACCESS_KEY, $env:AWS_SESSION_TOKEN)
$env:AWS_ACCESS_KEY_ID, $env:AWS_SECRET_ACCESS_KEY, $env:AWS_SESSION_TOKEN = $k[0], $k[1], $k[2]
try {
    $out = aws @args --region $Region 2>&1
    $code = $LASTEXITCODE
    Show $out
} finally {
    $env:AWS_ACCESS_KEY_ID, $env:AWS_SECRET_ACCESS_KEY, $env:AWS_SESSION_TOKEN = $saved
}
exit $code
