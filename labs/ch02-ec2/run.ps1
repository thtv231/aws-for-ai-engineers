# Run a shell command on the instance through Systems Manager Run Command and print what it printed.
# Usage:  ./labs/ch02-ec2/run.ps1 <instance-id> "curl -s localhost:8080/health"
param([Parameter(Mandatory)][string]$InstanceId, [Parameter(Mandatory)][string]$Command, [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$params = @{ commands = @($Command) } | ConvertTo-Json -Compress
$file = New-TemporaryFile
[IO.File]::WriteAllText($file, $params)
$cmd = aws ssm send-command --region $Region --instance-ids $InstanceId --document-name AWS-RunShellScript `
    --parameters "file://$file" --query Command.CommandId --output text
Remove-Item $file
do {
    Start-Sleep -Seconds 2
    $status = aws ssm get-command-invocation --region $Region --command-id $cmd --instance-id $InstanceId --query Status --output text 2>$null
} while ($status -in @("Pending", "InProgress", "Delayed", $null, ""))
aws ssm get-command-invocation --region $Region --command-id $cmd --instance-id $InstanceId --query StandardOutputContent --output text
if ($status -ne "Success") {
    aws ssm get-command-invocation --region $Region --command-id $cmd --instance-id $InstanceId --query StandardErrorContent --output text
    Write-Host "status: $status"
}
