param([int]$Port = 8545)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Join-Path (Split-Path $PSScriptRoot -Parent) 'blockchain')
try {
    & node scripts/server.mjs $Port
    if ($LASTEXITCODE -ne 0) { throw 'Local blockchain node stopped with an error.' }
} finally {
    Pop-Location
}
