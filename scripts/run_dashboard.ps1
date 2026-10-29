param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [ValidateRange(1024,65535)][int]$Port = 8501,
    [switch]$Restart
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    if ($Restart) { $inspection = & $Python -m edge.dashboard_process --port $Port --restart }
    else { $inspection = & $Python -m edge.dashboard_process --port $Port }
    if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the dashboard port; no unrelated process was stopped.' }
    $state = $inspection | ConvertFrom-Json
    if ($state.occupied) {
        if ($state.roadwatch) {
            Write-Host "RoadWatch is already running: http://localhost:$Port"
            Write-Host 'Refresh your browser, or use .\scripts\run_dashboard.ps1 -Restart to reload the dashboard.'
            return
        }
        throw "Port $Port belongs to another or unidentified process. Use .\scripts\run_dashboard.ps1 -Port 8502."
    }
    if ($state.restarted) { Write-Host 'Stopped the previous RoadWatch dashboard. Loading the updated app.' }
    & $Python -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port $Port --server.headless true --browser.gatherUsageStats false
    if ($LASTEXITCODE -ne 0) { throw 'Dashboard stopped with an error.' }
} finally { Pop-Location }
