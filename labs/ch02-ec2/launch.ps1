# Lesson 2.4: launch Amazon Linux 2023 on a t3.micro and run Brief v1 on it, started by user data.
# No SSH key, no open port: we talk to it through Systems Manager (run.ps1).
# Usage:  ./labs/ch02-ec2/launch.ps1 [-Summarizer extractive|bedrock] [-InstanceType t3.micro]
param([string]$Summarizer = "extractive", [string]$InstanceType = "t3.micro", [string]$Region = "us-east-1")
$ErrorActionPreference = "Stop"
$v1 = Join-Path (Split-Path $PSScriptRoot -Parent) "v1"
$ami = aws ssm get-parameter --region $Region --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 --query Parameter.Value --output text
Write-Host "Amazon Linux 2023 image: $ami"

# A security group with no inbound rules at all
$vpc = aws ec2 describe-vpcs --region $Region --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text
$sg = aws ec2 describe-security-groups --region $Region --filters Name=group-name,Values=brief-v1 Name=vpc-id,Values=$vpc --query "SecurityGroups[0].GroupId" --output text
if ($sg -eq "None") {
    $sg = aws ec2 create-security-group --region $Region --group-name brief-v1 --description "Brief v1: no inbound" --vpc-id $vpc --query GroupId --output text
}
Write-Host "Security group $sg (0 inbound rules)"

# User data: write the two app files, install a systemd service, start it
$app = [Convert]::ToBase64String([IO.File]::ReadAllBytes("$v1/brief_v1.py"))
$sum = [Convert]::ToBase64String([IO.File]::ReadAllBytes("$v1/summarize.py"))
$userData = @"
#!/bin/bash
set -e
mkdir -p /opt/brief
echo $app | base64 -d > /opt/brief/brief_v1.py
echo $sum | base64 -d > /opt/brief/summarize.py
dnf install -y python3-boto3 >/dev/null 2>&1 || true
cat > /etc/systemd/system/brief.service <<'UNIT'
[Unit]
Description=Brief v1
After=network-online.target
[Service]
Environment=SUMMARIZER=$Summarizer
Environment=AWS_DEFAULT_REGION=$Region
ExecStart=/usr/bin/python3 /opt/brief/brief_v1.py
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now brief
"@
$file = New-TemporaryFile
[IO.File]::WriteAllText($file, $userData.Replace("`r`n", "`n"))
$id = aws ec2 run-instances --region $Region --image-id $ami --instance-type $InstanceType `
    --iam-instance-profile Name=brief-ec2-role --security-group-ids $sg `
    --metadata-options HttpTokens=required `
    --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=brief-v1},{Key=project,Value=brief}]" `
    --user-data "file://$file" --query "Instances[0].InstanceId" --output text
Remove-Item $file
Write-Host "Launched $id ($InstanceType). Waiting until it is running..."
aws ec2 wait instance-running --region $Region --instance-ids $id
Write-Host "Running: $id. Waiting for Systems Manager and the app..."
$t0 = Get-Date
do {
    Start-Sleep -Seconds 5
    $ping = aws ssm describe-instance-information --region $Region --filters "Key=InstanceIds,Values=$id" --query "InstanceInformationList[0].PingStatus" --output text
} while ($ping -ne "Online" -and ((Get-Date) - $t0).TotalSeconds -lt 300)
& "$PSScriptRoot/run.ps1" $id "until curl -s localhost:8080/health; do sleep 2; done" -Region $Region | Out-Null
Write-Host ("Brief v1 is answering on {0}, {1:N0} s after running." -f $id, ((Get-Date) - $t0).TotalSeconds)
$id
