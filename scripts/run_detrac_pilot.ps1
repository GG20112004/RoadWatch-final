param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [int]$FramesPerSequence = 40,
    [switch]$SkipDownload,
    [switch]$PrepareOnly,
    [switch]$Train,
    [switch]$Expanded,
    [int]$Epochs = 20
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $env:YOLO_CONFIG_DIR = Join-Path (Get-Location) '.ultralytics'
    if ($PrepareOnly -and $Train) { throw 'PrepareOnly and Train cannot be used together.' }
    $prepareArgs = @('--frames-per-sequence', $FramesPerSequence)
    $evaluateArgs = @()
    $trainArgs = @('--epochs', $Epochs)
    if ($Expanded) {
        if (-not $PSBoundParameters.ContainsKey('FramesPerSequence')) { $prepareArgs = @('--frames-per-sequence', 80) }
        $prepareArgs += '--expanded'
        $evaluateArgs = @('--manifest', 'data/detrac-expanded/manifest.json', '--output', 'storage/detrac-expanded/baseline.json', '--calibrate')
        $trainArgs += '--expanded'
    }
    if (-not $SkipDownload) {
        & $Python -m edge.prepare_detrac @prepareArgs
        if ($LASTEXITCODE -ne 0) { throw 'UA-DETRAC pilot preparation failed.' }
    }
    if (-not $PrepareOnly) {
        & $Python -m edge.evaluate_detrac @evaluateArgs
        if ($LASTEXITCODE -ne 0) { throw 'UA-DETRAC baseline evaluation failed.' }
    }
    if ($Train) {
        & $Python -m edge.train_detrac @trainArgs
        if ($LASTEXITCODE -ne 0) { throw 'UA-DETRAC offline fine-tuning trial failed.' }
    }
} finally { Pop-Location }
