# Change some parameters of a deployed stack and keep every other value as it is (same template, no image rebuild).
# Usage:  ./labs/set-params.ps1 [-Stack brief] Idempotent=false PauseBeforeDone=60
[CmdletBinding(PositionalBinding = $false)]
param([string]$Stack = "brief", [string]$Region = "us-east-1", [Parameter(ValueFromRemainingArguments)][string[]]$Set)
$ErrorActionPreference = "Stop"
$new = @{}
foreach ($kv in $Set) {
    $k, $v = $kv -split "=", 2
    if ($null -eq $v) { throw "Expected Name=Value, got '$kv'" }
    $new[$k] = $v
}
$keys = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Parameters[].ParameterKey" --output text
if ($LASTEXITCODE -ne 0) { throw "stack $Stack not found" }
$keys = $keys -split "\s+"
foreach ($k in $new.Keys) { if ($keys -notcontains $k) { throw "$Stack has no parameter '$k'" } }
$list = foreach ($k in $keys) {
    if ($new.ContainsKey($k)) { "ParameterKey=$k,ParameterValue=$($new[$k])" } else { "ParameterKey=$k,UsePreviousValue=true" }
}
$t0 = Get-Date
aws cloudformation update-stack --region $Region --stack-name $Stack --use-previous-template --capabilities CAPABILITY_IAM --parameters $list --query StackId --output text | Out-Null
if ($LASTEXITCODE -ne 0) { throw "update-stack failed (no change, or a bad value)" }
aws cloudformation wait stack-update-complete --region $Region --stack-name $Stack
if ($LASTEXITCODE -ne 0) { throw "the update did not complete; see the stack events" }
Write-Host ("Updated $Stack in {0:N0} s: {1}" -f ((Get-Date) - $t0).TotalSeconds, ($Set -join ", "))
