# Shared by the chapter 5 scripts: names, and a function that fills {ACCOUNT} {REGION} {BUCKET} {TABLE} in a policy file.
$Region = if ($env:LAB_REGION) { $env:LAB_REGION } else { "us-east-1" }
$Role = "brief-lab-role"
$Account = aws sts get-caller-identity --query Account --output text
$Bucket = "brief-iam-lab-$Account"
$Table = "brief-iam-lab-jobs"
function Get-Policy([string]$Name) {
    $text = Get-Content "$PSScriptRoot/policies/$Name.json" -Raw
    $text = $text.Replace("{ACCOUNT}", $Account).Replace("{REGION}", $Region).Replace("{BUCKET}", $Bucket).Replace("{TABLE}", $Table)
    $file = New-TemporaryFile
    [IO.File]::WriteAllText($file, $text)
    return "file://$file"
}
