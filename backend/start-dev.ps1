$ErrorActionPreference = "Stop"

$backendDir = $PSScriptRoot
Set-Location -LiteralPath $backendDir

Remove-Item Env:REDIS_URL -ErrorAction SilentlyContinue
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
Remove-Item Env:JWT_SECRET -ErrorAction SilentlyContinue

$dbPath = Join-Path $backendDir "instance\transactions.db"
$env:DATABASE_URL = "sqlite:///" + ($dbPath -replace "\\", "/")
$env:FRONTEND_URL = "http://127.0.0.1:3000"
$env:COOKIE_SECURE = "false"
$env:PYTHONIOENCODING = "utf-8"

$pythonExe = Join-Path $backendDir "venv\Scripts\python.exe"
$appFile = Join-Path $backendDir "app.py"

& $pythonExe $appFile
