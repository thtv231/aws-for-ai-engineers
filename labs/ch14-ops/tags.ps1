# Lesson 14.3: everything tagged project=brief, grouped by type. (Stack tags reach the resources that support tags.)
# Usage:  ./labs/ch14-ops/tags.ps1 [-Stack brief]
param([string]$Stack = "brief", [string]$Region = "us-east-1")
# Deleted resources can stay in the tagging index for a while, so keep only those that belong to the stack running now
# (matched against the physical IDs CloudFormation lists for it).
$stackId = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].StackId" --output text
$ids = aws cloudformation list-stack-resources --region $Region --stack-name $Stack --query "StackResourceSummaries[].PhysicalResourceId" --output json | ConvertFrom-Json
$tails = @($ids | Where-Object { $_ } | ForEach-Object { ($_ -split "/")[-1] })
$arns = aws resourcegroupstaggingapi get-resources --region $Region --tag-filters Key=project,Values=brief --query "ResourceTagMappingList[].ResourceARN" --output json | ConvertFrom-Json
$mine = $arns | Where-Object {
    $a = $_
    ($a -eq $stackId) -or ($ids -contains $a) -or ($tails | Where-Object { $a.EndsWith("/$_") -or $a.EndsWith(":$_") })
}
# Type of each resource: service + resource type from the ARN (SQS and S3 ARNs end in the name, so the service alone)
$mine | ForEach-Object {
    $p = $_ -split ":"
    if ($p[2] -in @("sqs", "s3")) { $p[2] } else { $p[2] + ":" + ($p[5] -split "/")[0] }
} | Group-Object | Sort-Object Count -Descending |
    Select-Object @{n = "resources tagged project=brief"; e = { $_.Name } }, Count | Format-Table -AutoSize
Write-Host ("{0} resources in stack {1} carry the tag." -f @($mine).Count, $Stack)
Write-Host "Cost Explorer can split the bill by this tag only after it is activated as a cost allocation tag"
Write-Host "(./labs/ch14-ops/activate-tag.ps1, once per account; data appears within about 24 hours)."
