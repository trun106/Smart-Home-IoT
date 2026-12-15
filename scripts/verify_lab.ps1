param(
    [ValidateSet('simulator', 'hardware', 'live-coreiot')]
    [string]$Mode = 'simulator',
    [string]$Port,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$checker = Join-Path $PSScriptRoot 'verify_lab.py'
$arguments = @($checker, '--mode', $Mode)
if ($Port) { $arguments += @('--port', $Port) }
& $Python @arguments
exit $LASTEXITCODE
