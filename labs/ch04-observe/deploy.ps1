# Lesson 4.2: the chapter 3 stack plus logs, a 5xx metric filter and an alarm.
# Usage:  ./labs/ch04-observe/deploy.ps1 [-Stack brief-obs]
param([string]$Stack = "brief-obs", [string]$Region = "us-east-1")
& "$PSScriptRoot/../ch03-template/deploy.ps1" -Stack $Stack -Template "$PSScriptRoot/brief-v1-observe.yaml" -Region $Region
