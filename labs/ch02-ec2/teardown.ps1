# Terminate every brief-v1 instance, then delete the security group and the role from role.ps1.
# Usage:  ./labs/ch02-ec2/teardown.ps1
param([string]$Region = "us-east-1")
$ErrorActionPreference = "Continue"
$ids = aws ec2 describe-instances --region $Region --filters Name=tag:Name,Values=brief-v1 Name=instance-state-name,Values=pending,running,stopping,stopped --query "Reservations[].Instances[].InstanceId" --output text
if ($ids) {
    $list = $ids -split "\s+"
    aws ec2 terminate-instances --region $Region --instance-ids $list --query "TerminatingInstances[].[InstanceId,CurrentState.Name]" --output text
    aws ec2 wait instance-terminated --region $Region --instance-ids $list
}
$sg = aws ec2 describe-security-groups --region $Region --filters Name=group-name,Values=brief-v1 --query "SecurityGroups[0].GroupId" --output text
if ($sg -and $sg -ne "None") { aws ec2 delete-security-group --region $Region --group-id $sg | Out-Null }
$role = "brief-ec2-role"
aws iam remove-role-from-instance-profile --instance-profile-name $role --role-name $role 2>$null
aws iam delete-instance-profile --instance-profile-name $role 2>$null
aws iam detach-role-policy --role-name $role --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore 2>$null
aws iam delete-role --role-name $role 2>$null
Write-Host "Deleted brief-v1 instances, security group brief-v1 and role $role."

