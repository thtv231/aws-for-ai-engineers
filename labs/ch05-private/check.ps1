# Lesson 5.7: prove the four claims from inside the instance.
# Usage:  ./labs/ch05-private/check.ps1 [-Stack brief-private]
param([string]$Stack = "brief-private", [string]$Param = "/brief/api-key", [string]$Region = "us-east-1")
$out = aws cloudformation describe-stacks --region $Region --stack-name $Stack --query "Stacks[0].Outputs" --output json | ConvertFrom-Json
$id = ($out | Where-Object OutputKey -eq InstanceId).OutputValue
$bucket = ($out | Where-Object OutputKey -eq Bucket).OutputValue
$doc = "A private subnet has no route to the internet. Gateway endpoints reach S3 for free. Roles replace access keys."
$script = @"
echo '1. internet?';  curl -s -m 5 -o /dev/null https://example.com && echo '   reached it' || echo '   no route: timed out'
echo '2. where do its credentials come from?'; aws configure list | grep -E 'access_key|region' | sed 's/^/   /'
echo '3. POST without the key:'; curl -s -X POST --data-binary '$doc' localhost:8080/jobs; echo
echo '4. POST with the key from Parameter Store:'
KEY=`$(aws ssm get-parameter --name $Param --with-decryption --query Parameter.Value --output text)
curl -s -X POST -H "X-Api-Key: `$KEY" --data-binary '$doc' localhost:8080/jobs | cut -c1-90; echo
echo '5. list the bucket? the role may only Get and Put objects:'; aws s3 ls s3://$bucket 2>&1 | grep -o 'not authorized to perform: [a-z0-9:]*[A-Za-z]*' | sed 's/^/   /'
"@
& "$PSScriptRoot/../ch02-ec2/run.ps1" $id $script.Replace("`r`n", "`n") -Region $Region
Write-Host "From the laptop (admin): what Brief stored in S3"
aws s3 ls "s3://$bucket" --recursive --region $Region
