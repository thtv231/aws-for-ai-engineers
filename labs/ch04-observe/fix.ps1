# Lesson 4.2: remove the bad override from break.ps1 and restart Brief.
# Usage:  ./labs/ch04-observe/fix.ps1 [-Stack brief-obs]
param([string]$Stack = "brief-obs", [string]$Region = "us-east-1")
$id = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='InstanceId'].OutputValue" --output text
& "$PSScriptRoot/../ch02-ec2/run.ps1" $id "rm -f /etc/systemd/system/brief.service.d/broken.conf && systemctl daemon-reload && systemctl restart brief && sleep 1 && systemctl show brief -p Environment" -Region $Region
