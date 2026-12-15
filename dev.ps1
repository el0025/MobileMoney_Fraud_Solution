$ErrorActionPreference = "Stop"

$rootDir = $PSScriptRoot
$backendScript = Join-Path $rootDir "backend\start-dev.ps1"
$frontendScript = Join-Path $rootDir "frontend\start-dev.ps1"

Start-Process `
    -FilePath "powershell.exe" `
    -ArgumentList "-NoExit -ExecutionPolicy Bypass -File `"$backendScript`"" `
    -WorkingDirectory (Join-Path $rootDir "backend")

Start-Process `
    -FilePath "powershell.exe" `
    -ArgumentList "-NoExit -ExecutionPolicy Bypass -File `"$frontendScript`"" `
    -WorkingDirectory (Join-Path $rootDir "frontend")
