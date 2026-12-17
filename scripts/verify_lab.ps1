param(
    [ValidateSet('simulator', 'hardware', 'live-coreiot')]
    [string]$Mode = 'simulator',
    [string]$Port,
    [string]$Python
)
if (-not $Python) {
    $ProjectPython = Join-Path (Split-Path -Parent $PSScriptRoot) '.venv/Scripts/python.exe'
    $Python = if (Test-Path -LiteralPath $ProjectPython -PathType Leaf) { $ProjectPython } else { 'python' }
}
$ErrorActionPreference = 'Stop'
$checker = Join-Path $PSScriptRoot 'verify_lab.py'
$arguments = @($checker, '--mode', $Mode)
if ($Port) { $arguments += @('--port', $Port) }
& $Python @arguments
exit $LASTEXITCODE
