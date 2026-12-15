param([string]$Checkout, [string]$DataDir, [switch]$InstallDependencies)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Checkout) { $Checkout = Join-Path (Split-Path -Parent $Root) 'py-xiaozhi' }
if (-not $DataDir) { $DataDir = $env:XIAOZHI_DATA_DIR }
if (-not $DataDir) {
    $Existing = Join-Path $Root 'lab-evidence/xiaozhi-desktop-data'
    if (Test-Path -LiteralPath $Existing) { $DataDir = $Existing }
}
$Python = Join-Path $Checkout '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    if (-not $InstallDependencies) { throw 'XiaoZhi virtual environment is missing. Repeat with -InstallDependencies for the pinned checkout.' }
    $Revision = git -C $Checkout rev-parse HEAD
    if ($LASTEXITCODE -ne 0 -or $Revision -ne 'd842a6baee228b274c74b2d90f3167bd637ad19f') { throw 'Install dependencies only at the pinned XiaoZhi revision.' }
    Push-Location $Checkout
    try {
        uv sync --locked --extra gui
        if ($LASTEXITCODE -ne 0) { throw 'Pinned XiaoZhi dependency installation failed.' }
    } finally { Pop-Location }
}
$Arguments = @('--checkout', $Checkout, '--install')
if ($DataDir) { $Arguments += @('--data-dir', $DataDir) }
& $Python (Join-Path $PSScriptRoot 'check_xiaozhi_plugin.py') @Arguments
if ($LASTEXITCODE -ne 0) { throw 'XiaoZhi adapter setup or tool validation failed.' }
