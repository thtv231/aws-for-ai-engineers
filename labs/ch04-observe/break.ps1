# Lesson 4.2: misconfigure Brief on purpose (Bedrock + a model ID that does not exist), so every job answers 502.
# A systemd drop-in overrides two settings; fix.ps1 removes it.
# Usage:  ./labs/ch04-observe/break.ps1 [-Stack brief-obs]
param([string]$Stack = "brief-obs", [string]$Region = "us-east-1")
$id = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='InstanceId'].OutputValue" --output text
& "$PSScriptRoot/../ch02-ec2/run.ps1" $id "mkdir -p /etc/systemd/system/brief.service.d && printf '[Service]\nEnvironment=SUMMARIZER=bedrock\nEnvironment=MODEL_ID=amazon.nova-nope-v1:0\n' > /etc/systemd/system/brief.service.d/broken.conf && systemctl daemon-reload && systemctl restart brief && sleep 1 && systemctl show brief -p Environment" -Region $Region
