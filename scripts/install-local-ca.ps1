param(
  [switch]$ExportOnly
)

$ErrorActionPreference = "Stop"

$projectRoot = [System.IO.Path]::GetFullPath(
  (Join-Path $PSScriptRoot "..")
)
$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) {
  $dockerDesktopBin = Join-Path $env:LOCALAPPDATA `
    "Programs\DockerDesktop\resources\bin"
  if (Test-Path -LiteralPath $dockerDesktopBin) {
    $env:PATH = "$dockerDesktopBin;$env:PATH"
    $docker = Get-Command docker -ErrorAction SilentlyContinue
  }
}
if (-not $docker) {
  throw "Docker CLI introuvable dans PATH."
}

$certDirectory = Join-Path $projectRoot "nginx\certs"
$caPath = Join-Path $certDirectory "local-dev-ca.crt"
New-Item -ItemType Directory -Force -Path $certDirectory | Out-Null

& docker compose -f (Join-Path $projectRoot "docker-compose.yml") `
  cp "nginx:/etc/nginx/certs/dev-ca.crt" $caPath
if ($LASTEXITCODE -ne 0) {
  throw "Impossible d'exporter le certificat de l'autorite locale depuis Nginx."
}

$certificate = Get-PfxCertificate -FilePath $caPath
Write-Output "Autorite locale exportee : $($certificate.Subject)"
Write-Output "Empreinte SHA-1 : $($certificate.Thumbprint)"

if (-not $ExportOnly) {
  Import-Certificate `
    -CertStoreLocation "Cert:\CurrentUser\Root" `
    -FilePath $caPath | Out-Null
  Write-Output "Autorite locale importee dans CurrentUser\\Root."
  Write-Output "Redemarrez completement Chrome pour supprimer l'avertissement."
}
