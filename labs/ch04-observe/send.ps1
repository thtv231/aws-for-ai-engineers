# Send N documents to Brief v1 on the instance (through Systems Manager) and print each HTTP status.
# Usage:  ./labs/ch04-observe/send.ps1 [-Count 5] [-Stack brief-obs]
param([int]$Count = 5, [string]$Stack = "brief-obs", [string]$Region = "us-east-1")
$id = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs[?OutputKey=='InstanceId'].OutputValue" --output text
$doc = "Logs record what happened. Metrics count it. Alarms tell you when the count crosses a line. Dashboards show the trend."
& "$PSScriptRoot/../ch02-ec2/run.ps1" $id "for i in `$(seq $Count); do curl -s -o /dev/null -w '%{http_code} ' -X POST --data-binary '$doc' localhost:8080/jobs; done; echo" -Region $Region
