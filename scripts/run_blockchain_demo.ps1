param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
& $Python -m edge.demo_blockchain
if ($LASTEXITCODE -ne 0) { throw 'Blockchain check failed. Keep run_blockchain_node.ps1 running in another terminal.' }
