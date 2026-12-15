$ErrorActionPreference = "Stop"

$frontendDir = $PSScriptRoot
Set-Location -LiteralPath $frontendDir

$env:HOST = "127.0.0.1"
Remove-Item Env:BROWSER -ErrorAction SilentlyContinue

npm.cmd start
