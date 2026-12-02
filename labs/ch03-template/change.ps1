# Lesson 3.5: propose a change as a change set, print what CloudFormation would do, and run it only with -Execute.
# Usage:  ./labs/ch03-template/change.ps1 -InstanceType t3.small            # preview only
#         ./labs/ch03-template/change.ps1 -InstanceType t3.small -Execute   # preview, then apply
param([string]$Stack = "brief-v1", [string]$Template = "$PSScriptRoot/brief-v1.yaml", [string]$InstanceType = "t3.small", [string]$Summarizer = "extractive",
      [switch]$Execute, [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$name = "change-" + (Get-Date -Format "HHmmss")
aws cloudformation create-change-set --region $Region --stack-name $Stack --change-set-name $name `
    --template-body "file://$Template" --capabilities CAPABILITY_IAM `
    --parameters ParameterKey=InstanceType,ParameterValue=$InstanceType ParameterKey=Summarizer,ParameterValue=$Summarizer `
    --query Id --output text | Out-Null
aws cloudformation wait change-set-create-complete --region $Region --stack-name $Stack --change-set-name $name
Write-Host "Change set ${name}: what would change"
aws cloudformation describe-change-set --region $Region --stack-name $Stack --change-set-name $name `
    --query "Changes[].ResourceChange.[Action,LogicalResourceId,ResourceType,Replacement,join(',',Scope)]" --output table
if ($Execute) {
    $t0 = Get-Date
    aws cloudformation execute-change-set --region $Region --stack-name $Stack --change-set-name $name
    aws cloudformation wait stack-update-complete --region $Region --stack-name $Stack
    Write-Host ("Applied in {0:N0} s. Instance type now:" -f ((Get-Date) - $t0).TotalSeconds)
    aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='InstanceType'].OutputValue" --output text
} else {
    aws cloudformation delete-change-set --region $Region --stack-name $Stack --change-set-name $name
    Write-Host "Not applied (add -Execute to apply). Change set deleted."
}
