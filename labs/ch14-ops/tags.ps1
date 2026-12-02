# Lesson 14.3: everything tagged project=brief, grouped by type. (Stack tags reach the resources that support tags.)
# Usage:  ./labs/ch14-ops/tags.ps1
param([string]$Region = "us-east-1")
$arns = aws resourcegroupstaggingapi get-resources --region $Region --tag-filters Key=project,Values=brief --query "ResourceTagMappingList[].ResourceARN" --output json | ConvertFrom-Json
$arns | ForEach-Object { ($_ -split ":")[2] + ":" + (($_ -split ":")[5] -split "/")[0] } | Group-Object | Sort-Object Count -Descending |
    Select-Object @{n = "resources tagged project=brief"; e = { $_.Name } }, Count | Format-Table -AutoSize
Write-Host "Cost Explorer can split the bill by this tag only after it is activated as a cost allocation tag"
Write-Host "(./labs/ch14-ops/activate-tag.ps1, once per account; data appears within about 24 hours)."
