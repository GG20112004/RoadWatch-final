param(
    [string]$Python = 'python',
    [string]$EvidenceFile,
    [string]$AccessLogDatabase = 'storage/access_log.sqlite3',
    [string]$OutputDirectory = 'work/security-demo-tampered'
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
Push-Location -LiteralPath $Root
try {
    if (-not $EvidenceFile) {
        $candidate = Get-ChildItem -LiteralPath 'storage/evidence' -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object { $_.Extension -in '.gif', '.png', '.jpg', '.jpeg' } |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if (-not $candidate) { throw 'No evidence image found. Pass -EvidenceFile <path>.' }
        $EvidenceFile = $candidate.FullName
    }
    $EvidenceFile = [System.IO.Path]::GetFullPath($EvidenceFile)
    $AccessLogDatabase = [System.IO.Path]::GetFullPath($AccessLogDatabase)
    $OutputDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
    if (-not (Test-Path -LiteralPath $EvidenceFile -PathType Leaf)) { throw "Evidence file not found: $EvidenceFile" }
    if (-not (Test-Path -LiteralPath $AccessLogDatabase -PathType Leaf)) { throw "Access log database not found: $AccessLogDatabase" }

    $TamperedDatabase = Join-Path $OutputDirectory 'access_log.tampered.sqlite3'
    $EscapedDatabase = $TamperedDatabase.Replace("'", "''")
    Write-Host 'RoadWatch security demo — run these steps in order:'
    Write-Host '1. If needed, enroll an admin with MFA: .\scripts\set_login.ps1 -Python .\.venv\Scripts\python.exe -Mfa.'
    Write-Host '2. Start the local Hardhat node in a separate terminal: .\scripts\run_blockchain_node.ps1.'
    Write-Host '3. Start RoadWatch: .\scripts\run_dashboard.ps1 -Python .\.venv\Scripts\python.exe; sign in as admin.'
    Write-Host '4. Initialize under Details > Evidence ledger; in Access log, click Verify log integrity, then Anchor log on blockchain.'
    Write-Host '5. This script now makes tampered copies only; it never edits the originals.'
    Write-Host '6. To show the copied database in the UI, use a new terminal and run:'
    Write-Host "   `$env:ROAD_DEMO_ACCESS_LOG = '$EscapedDatabase'"
    Write-Host '   .\scripts\run_dashboard.ps1 -Python .\.venv\Scripts\python.exe -Port 8502'
    Write-Host '7. Sign in, open Access log, and click Verify log integrity and Verify log against blockchain.'
    Write-Host "Evidence source: $EvidenceFile"
    Write-Host "Access-log source: $AccessLogDatabase"

    & $Python (Join-Path $PSScriptRoot 'demo_security_tamper.py') `
        --evidence-file $EvidenceFile --database $AccessLogDatabase --output-directory $OutputDirectory
    if ($LASTEXITCODE -ne 0) { throw 'Tamper-copy helper failed; source files were not intentionally modified.' }
} finally { Pop-Location }
