param([ValidateSet("docker","local","tls")][string]$Mode="docker")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .env)) {
  $bytes = New-Object byte[] 32
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $rng.GetBytes($bytes)
  $rng.Dispose()
  $token = -join ($bytes | ForEach-Object {$_.ToString("x2")})
  ((Get-Content .env.example -Raw) -replace '(?m)^ADMIN_TOKEN=\r?$', "ADMIN_TOKEN=$token") | Set-Content -Encoding ascii .env
  Write-Host "Created .env. Keep ADMIN_TOKEN private."
}
if ($Mode -eq "docker") {
  docker compose up -d --build
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} elseif ($Mode -eq "tls") {
  if (-not (Test-Path ssl)) { New-Item -ItemType Directory ssl | Out-Null }
  docker compose -f compose.yml -f compose.tls.yml up -d --build
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
  Get-Content .env | ForEach-Object {
    if ($_ -match '^([A-Z_]+)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1],$Matches[2],"Process") }
  }
  $port = if ($env:HTTP_PORT) {$env:HTTP_PORT} else {"8080"}
  $tlsPort = if ($env:HTTPS_PORT) {$env:HTTPS_PORT} else {"8443"}
  python radio_api/server.py --port $port --tls-port $tlsPort --data data
}
