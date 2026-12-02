# Change some parameters of a deployed stack and keep every other value as it is (same template, no image rebuild).
# Usage:  ./labs/set-params.ps1 -Stack brief Idempotent=false PauseBeforeDone=60
param([string]$Stack = "brief", [string]$Region = "us-east-1", [Parameter(ValueFromRemainingArguments)][string[]]$Set)
$ErrorActionPreference = "Stop"
$new = @{}
foreach ($kv in $Set) { $k, $v = $kv -split "=", 2; $new[$k] = $v }
$keys = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Parameters[].ParameterKey" --output text
$list = foreach ($k in ($keys -split "\s+")) {
    if ($new.ContainsKey($k)) { "ParameterKey=$k,ParameterValue=$($new[$k])" } else { "ParameterKey=$k,UsePreviousValue=true" }
}
$t0 = Get-Date
aws cloudformation update-stack --region $Region --stack-name $Stack --use-previous-template --capabilities CAPABILITY_IAM --parameters $list --query StackId --output text | Out-Null
aws cloudformation wait stack-update-complete --region $Region --stack-name $Stack
Write-Host ("Updated $Stack in {0:N0} s: {1}" -f ((Get-Date) - $t0).TotalSeconds, ($Set -join ", "))
