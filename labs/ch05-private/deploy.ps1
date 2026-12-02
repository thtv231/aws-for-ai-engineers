# Lesson 5.7: create the API key in Parameter Store (a SecureString, never printed), then the private stack.
# Usage:  ./labs/ch05-private/deploy.ps1 [-Stack brief-private]
param([string]$Stack = "brief-private", [string]$Param = "/brief/api-key", [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$exists = aws ssm describe-parameters --region $Region --parameter-filters "Key=Name,Values=$Param" --query "Parameters[0].Name" --output text
if ($exists -eq "None") {
    $key = -join ((48..57) + (97..122) | Get-Random -Count 32 | ForEach-Object { [char]$_ })
    aws ssm put-parameter --region $Region --name $Param --type SecureString --value $key --query Version --output text | Out-Null
    Write-Host "Stored a random API key as SecureString $Param (not shown)."
}
& "$PSScriptRoot/../ch03-template/deploy.ps1" -Stack $Stack -Template "$PSScriptRoot/brief-v1-private.yaml" -Region $Region
