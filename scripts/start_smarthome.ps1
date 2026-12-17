param(
    [ValidateSet('hardware', 'simulator')]
    [string]$Mode = 'hardware',
    [string]$Port,
    [string]$Python
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Python) {
    $ProjectPython = Join-Path $Root '.venv/Scripts/python.exe'
    $Python = if (Test-Path -LiteralPath $ProjectPython -PathType Leaf) { $ProjectPython } else { 'python' }
}
$DashboardPath = Join-Path $Root 'web-dashboard'
$Next = Join-Path $DashboardPath 'node_modules/next/dist/bin/next'
if (-not (Test-Path -LiteralPath $Next)) {
    throw 'Install dashboard dependencies first with npm.cmd --prefix web-dashboard ci.'
}
if (-not (Test-Path -LiteralPath (Join-Path $DashboardPath '.next/BUILD_ID'))) {
    throw 'Build the dashboard first with npm.cmd --prefix web-dashboard run build.'
}
$Logs = Join-Path $Root ('lab-evidence/start-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Logs | Out-Null
$GatewayArgs = @('scripts/start_gateway.py', $Mode)
if ($Port) {
    if ($Mode -ne 'hardware' -or $Port -notmatch '^COM[0-9]+$') {
        throw 'Pass a confirmed Windows COM port only in hardware mode.'
    }
    $GatewayArgs += @('--serial-port', $Port)
}
$Gateway = $null
$Dashboard = $null
try {
    $Gateway = Start-Process -FilePath $Python -ArgumentList $GatewayArgs -WorkingDirectory $Root `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $Logs 'gateway.stdout.log') `
        -RedirectStandardError (Join-Path $Logs 'gateway.stderr.log')
    $Dashboard = Start-Process -FilePath 'node.exe' `
        -ArgumentList @('node_modules/next/dist/bin/next', 'start', '--hostname', '127.0.0.1') `
        -WorkingDirectory $DashboardPath -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $Logs 'dashboard.stdout.log') `
        -RedirectStandardError (Join-Path $Logs 'dashboard.stderr.log')
    Write-Host 'Gateway http://127.0.0.1:8000/health'
    Write-Host 'Dashboard http://127.0.0.1:3000'
    Write-Host "Logs $Logs"
    Write-Host 'Press Ctrl+C to stop both processes.'
    while (-not $Gateway.HasExited -and -not $Dashboard.HasExited) { Start-Sleep -Seconds 1 }
    throw "A process exited. Check $Logs."
}
finally {
    foreach ($Process in @($Gateway, $Dashboard)) {
        if ($null -ne $Process -and -not $Process.HasExited) {
            Stop-Process -InputObject $Process -ErrorAction SilentlyContinue
        }
    }
}
