# Lesson 9.5: push the image to a private ECR repository so Fargate can pull it.
# Usage:  ./labs/ch09-worker/push.ps1 [-Repo brief-worker-lab]
param([string]$Repo = "brief-worker-lab", [string]$Region = "us-east-1")
$ErrorActionPreference = "Continue"   # docker writes progress to stderr; we check $LASTEXITCODE instead
$account = aws sts get-caller-identity --query Account --output text
$registry = "$account.dkr.ecr.$Region.amazonaws.com"
$found = aws ecr describe-repositories --region $Region --query "repositories[?repositoryName=='$Repo'].repositoryName" --output text
if (-not $found) {
    aws ecr create-repository --repository-name $Repo --region $Region --image-scanning-configuration scanOnPush=true | Out-Null
    Write-Host "Created ECR repository $Repo (scan on push)."
}
cmd /c "aws ecr get-login-password --region $Region | docker login --username AWS --password-stdin $registry"
$tag = Get-Date -Format "yyyyMMdd-HHmmss"
docker tag brief-worker:local "${registry}/${Repo}:$tag"
$t0 = Get-Date
docker push "${registry}/${Repo}:$tag"
if ($LASTEXITCODE -ne 0) { throw "docker push failed" }
Write-Host ("Pushed in {0:N1} s. What ECR stores:" -f ((Get-Date) - $t0).TotalSeconds)
aws ecr describe-images --region $Region --repository-name $Repo `
    --query "imageDetails[?imageTags].{tag:imageTags[0],compressed_MB:to_string(imageSizeInBytes),pushed:imagePushedAt}" --output table
