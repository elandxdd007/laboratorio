# Runs several Mini-SEAL conditions one after another and logs each to _logs\run_<name>.txt
# Example: powershell -NoProfile -File run_batch.ps1 "A" "D" "B --limit 5" "C --limit 5"
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
$env:PYTHONIOENCODING = "utf-8"
New-Item -ItemType Directory -Force _logs | Out-Null
foreach ($spec in $args) {
    $name = ($spec -replace '[^A-Za-z0-9]+', '_').Trim('_')
    $log = "_logs\run_$name.txt"
    "=== $spec  start $(Get-Date -Format s)" | Out-File $log -Encoding utf8
    $parts = @("-u", "run_experiment.py", "--condition") + ($spec -split ' ')
    & .\.venv\Scripts\python.exe @parts 2>&1 | ForEach-Object { "$_" } | Out-File $log -Append -Encoding utf8
    "=== $spec  end $(Get-Date -Format s) exit=$LASTEXITCODE" | Out-File $log -Append -Encoding utf8
}
"ALL DONE $(Get-Date -Format s)" | Out-File _logs\batch_done.txt -Encoding utf8
