# Lesson 6.6: what EventBridge wrote to the log group for each new upload: time, key, size, reason.
# (The full event also holds your account ID and your public IP address; this prints only the useful fields.)
# Usage:  ./labs/ch06-s3/events.ps1 [-Stack brief-uploads] [-Since 30m]
param([string]$Stack = "brief-uploads", [string]$Since = "30m", [string]$Region = "us-east-1")
$group = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='LogGroup'].OutputValue" --output text
$events = aws logs filter-log-events --region $Region --log-group-name $group `
    --start-time ([DateTimeOffset]::UtcNow.AddMinutes(-[int]($Since.TrimEnd('m'))).ToUnixTimeMilliseconds()) `
    --query "events[].message" --output json | ConvertFrom-Json
$events | ForEach-Object { $_ | ConvertFrom-Json } | ForEach-Object {
    [pscustomobject]@{ time = $_.time; event = $_.'detail-type'; key = $_.detail.object.key; bytes = $_.detail.object.size; reason = $_.detail.reason }
} | Format-Table -AutoSize
