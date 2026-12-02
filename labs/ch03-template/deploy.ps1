# Lesson 3.5: create the Brief v1 stack from brief-v1.yaml and wait until it is done.
# Usage:  ./labs/ch03-template/deploy.ps1 [-Stack brief-v1] [-InstanceType t3.micro]
param([string]$Stack = "brief-v1", [string]$Template = "$PSScriptRoot/brief-v1.yaml", [string]$InstanceType = "t3.micro", [string]$Summarizer = "extractive", [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$t0 = Get-Date
aws cloudformation create-stack --region $Region --stack-name $Stack `
    --template-body "file://$Template" --capabilities CAPABILITY_IAM `
    --parameters ParameterKey=InstanceType,ParameterValue=$InstanceType ParameterKey=Summarizer,ParameterValue=$Summarizer `
    --tags Key=project,Value=brief --query StackId --output text | Out-Null
Write-Host "Creating stack $Stack..."
aws cloudformation wait stack-create-complete --region $Region --stack-name $Stack
Write-Host ("Created in {0:N0} s:" -f ((Get-Date) - $t0).TotalSeconds)
aws cloudformation describe-stack-resources --region $Region --stack-name $Stack `
    --query "StackResources[].[LogicalResourceId,ResourceType,ResourceStatus]" --output table
