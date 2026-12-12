$ErrorActionPreference = "Stop"

$frontendDir = $PSScriptRoot
Set-Location -LiteralPath $frontendDir

$backendEnv = Join-Path (Split-Path $frontendDir -Parent) "backend\.env"
$apiKeyLine = Get-Content -LiteralPath $backendEnv -ErrorAction SilentlyContinue |
    Where-Object { $_ -match '^\s*API_KEY\s*=' } |
    Select-Object -First 1

if ($apiKeyLine) {
    $env:REACT_APP_API_KEY = ($apiKeyLine -replace '^\s*API_KEY\s*=\s*', '').Trim()
}

$env:HOST = "127.0.0.1"
Remove-Item Env:BROWSER -ErrorAction SilentlyContinue

npm.cmd start
