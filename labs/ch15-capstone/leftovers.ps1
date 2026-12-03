# Lesson 15.2: the teardown checklist. Counts everything in the Region that can still bill you, read-only.
# Run it before and after ./scripts/teardown.ps1; after, every line that bills while idle should read 0.
# Usage:  ./labs/ch15-capstone/leftovers.ps1 [-Region us-east-1]
param([string]$Region = "us-east-1")
$R = @("--region", $Region)

function Count-Of($json) { if (-not $json) { return 0 }; @(($json | Out-String | ConvertFrom-Json) | ForEach-Object { $_ } | Where-Object { $_ }).Count }
function Ecs-Services {
    $all = @()
    foreach ($c in @((aws ecs list-clusters @R --query "clusterArns" --output json | Out-String | ConvertFrom-Json) | ForEach-Object { $_ })) {
        $all += @((aws ecs list-services @R --cluster $c --query "serviceArns" --output json | Out-String | ConvertFrom-Json) | ForEach-Object { $_ })
    }
    ConvertTo-Json -InputObject @($all)
}

$logMB = [math]::Round([double](aws logs describe-log-groups @R --query "sum(logGroups[].storedBytes)" --output text) / 1MB, 1)
$rows = @(
    # what, count, bills while idle?
    @("CloudFormation stacks", (Count-Of (aws cloudformation list-stacks @R --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE UPDATE_ROLLBACK_COMPLETE ROLLBACK_COMPLETE DELETE_FAILED --query "StackSummaries[].StackName" --output json)), "-"),
    @("EC2 instances (not terminated)", (Count-Of (aws ec2 describe-instances @R --filters Name=instance-state-name,Values=pending,running,stopping,stopped --query "Reservations[].Instances[].InstanceId" --output json)), "yes, by the hour (disk even when stopped)"),
    @("NAT gateways", (Count-Of (aws ec2 describe-nat-gateways @R --filter Name=state,Values=pending,available --query "NatGateways[].NatGatewayId" --output json)), "yes, by the hour"),
    @("Elastic IPs", (Count-Of (aws ec2 describe-addresses @R --query "Addresses[].AllocationId" --output json)), "yes, by the hour"),
    @("Load balancers", (Count-Of (aws elbv2 describe-load-balancers @R --query "LoadBalancers[].LoadBalancerArn" --output json)), "yes, by the hour"),
    @("VPC endpoints (interface)", (Count-Of (aws ec2 describe-vpc-endpoints @R --filters Name=vpc-endpoint-type,Values=Interface --query "VpcEndpoints[].VpcEndpointId" --output json)), "yes, by the hour"),
    @("ECS services", (Count-Of (Ecs-Services)), "yes, by the hour while tasks run"),
    @("ECR repositories", (Count-Of (aws ecr describe-repositories @R --query "repositories[].repositoryName" --output json)), "storage only"),
    @("S3 buckets (all Regions)", (Count-Of (aws s3api list-buckets --query "Buckets[].Name" --output json)), "storage only"),
    @("DynamoDB tables", (Count-Of (aws dynamodb list-tables @R --query "TableNames" --output json)), "storage only"),
    @("SQS queues", (Count-Of (aws sqs list-queues @R --query "QueueUrls" --output json)), "no"),
    @("Lambda functions", (Count-Of (aws lambda list-functions @R --query "Functions[].FunctionName" --output json)), "no"),
    @("CloudWatch alarms", (Count-Of (aws cloudwatch describe-alarms @R --query "MetricAlarms[].AlarmName" --output json)), "yes, `$0.10 a month each"),
    @("CloudWatch dashboards", (Count-Of (aws cloudwatch list-dashboards @R --query "DashboardEntries[].DashboardName" --output json)), "a few free, then monthly"),
    @("CloudWatch log groups ($logMB MB)", (Count-Of (aws logs describe-log-groups @R --query "logGroups[].logGroupName" --output json)), "storage only (cents)")
)
$rows | ForEach-Object { [pscustomobject]@{ "in $Region" = $_[0]; count = $_[1]; "bills while idle?" = $_[2] } } | Format-Table -AutoSize
$idle = @($rows | Where-Object { $_[2] -match "^yes" -and $_[1] -gt 0 }).Count
if ($idle -eq 0) { Write-Host "Clean: nothing left that bills while idle (storage only lines cost cents per GB)." }
else { Write-Host "$idle kind(s) of resource still bill while idle: delete them." }
