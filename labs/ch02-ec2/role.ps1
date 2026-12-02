# Lesson 2.4: a ready-made role for the instance, so Session Manager / Run Command can reach it with no SSH key.
# (Chapter 5 explains roles.) Safe to run twice.
# Usage:  ./labs/ch02-ec2/role.ps1
$ErrorActionPreference = "Stop"
$role = "brief-ec2-role"
$trust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$exists = aws iam list-roles --query "Roles[?RoleName=='$role'].RoleName" --output text
if (-not $exists) {
    $file = New-TemporaryFile
    [IO.File]::WriteAllText($file, $trust)
    aws iam create-role --role-name $role --assume-role-policy-document "file://$file" --tags Key=project,Value=brief --query Role.RoleName --output text
    Remove-Item $file
    aws iam attach-role-policy --role-name $role --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
    aws iam create-instance-profile --instance-profile-name $role --query InstanceProfile.InstanceProfileName --output text | Out-Null
    aws iam add-role-to-instance-profile --instance-profile-name $role --role-name $role
    Write-Host "Created role and instance profile $role (IAM needs ~10 s before EC2 can use it)."
} else {
    Write-Host "Role $role already exists."
}
