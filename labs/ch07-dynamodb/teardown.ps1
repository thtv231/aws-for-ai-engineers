# Lesson 7.4: delete the jobs table stack.
param([string]$Stack = "brief-jobs", [string]$Region = "us-east-1")
& "$PSScriptRoot/../ch03-template/teardown.ps1" -Stack $Stack -Region $Region
