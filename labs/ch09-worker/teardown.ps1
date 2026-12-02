# Lesson 9.5: delete the lab repository with its images, and the local image.
param([string]$Repo = "brief-worker-lab", [string]$Region = "us-east-1")
aws ecr delete-repository --region $Region --repository-name $Repo --force --query repository.repositoryName --output text 2>$null
docker image rm brief-worker:local 2>$null | Out-Null
Write-Host "Deleted repository $Repo and the local image."
