# Lesson 14.3: render the stack's dashboard widgets to PNG files (the same graphs the console shows).
# Usage:  ./labs/ch14-ops/dashboard.ps1 [-Stack brief] [-Hours 1]
param([string]$Stack = "brief", [int]$Hours = 1, [string]$Region = "us-east-1", [string]$OutDir = "dashboard")
$name = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='DashboardName'].OutputValue" --output text
$body = aws cloudwatch get-dashboard --region $Region --dashboard-name $name --query DashboardBody --output text | ConvertFrom-Json
New-Item -ItemType Directory -Force $OutDir | Out-Null
$i = 0
foreach ($w in $body.widgets) {
    $i++
    $p = $w.properties
    $spec = @{ title = $p.title; metrics = $p.metrics; stat = $p.stat; period = $p.period; region = $p.region; width = 800; height = 400; start = "-PT$($Hours)H" } | ConvertTo-Json -Depth 10 -Compress
    $file = New-TemporaryFile; [IO.File]::WriteAllText($file, $spec)
    $png = Join-Path $OutDir ("{0}-{1}.png" -f $i, ($p.title -replace "[^A-Za-z]+", "-").Trim("-").ToLower())
    $b64 = aws cloudwatch get-metric-widget-image --region $Region --metric-widget "file://$file" --query MetricWidgetImage --output text
    [IO.File]::WriteAllBytes($png, [Convert]::FromBase64String($b64))
    Remove-Item $file
    Write-Host "wrote $png"
}
