# Lesson 7.4: create the jobs table stack.
param([string]$Stack = "brief-jobs", [string]$Region = "us-east-1")
$t0 = Get-Date
aws cloudformation deploy --region $Region --stack-name $Stack --template-file "$PSScriptRoot/jobs-table.yaml" --tags project=brief | Out-Null
Write-Host ("Stack $Stack ready in {0:N0} s. Table:" -f ((Get-Date) - $t0).TotalSeconds)
aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='Table'].OutputValue" --output text
