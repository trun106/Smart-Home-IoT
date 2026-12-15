param([string]$Checkout, [string]$DataDir, [string]$GatewayUrl = 'http://127.0.0.1:8000')
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Checkout) { $Checkout = Join-Path (Split-Path -Parent $Root) 'py-xiaozhi' }
if (-not $DataDir) { $DataDir = $env:XIAOZHI_DATA_DIR }
if (-not $DataDir) {
    $Existing = Join-Path $Root 'lab-evidence/xiaozhi-desktop-data'
    if (Test-Path -LiteralPath $Existing) { $DataDir = $Existing }
}
$Gateway = [Uri]$GatewayUrl
if (-not $Gateway.IsLoopback -or $Gateway.Scheme -notin @('http', 'https') -or $Gateway.UserInfo) {
    throw 'Use the local gateway URL without embedded credentials.'
}
$Python = Join-Path $Checkout '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $Python)) { throw 'Run scripts/setup_xiaozhi.ps1 for the installed client first.' }
$Revision = git -c "safe.directory=$($Checkout.Replace('\','/'))" -C $Checkout rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $Revision -ne 'd842a6baee228b274c74b2d90f3167bd637ad19f') { throw 'Run with the pinned XiaoZhi checkout.' }
$PreviousToken = $env:GATEWAY_MCP_TOKEN
$PreviousUrl = $env:GATEWAY_API_URL
$PreviousData = $env:XIAOZHI_DATA_DIR
try {
    if (-not $env:GATEWAY_MCP_TOKEN) {
        $Secret = Read-Host 'Gateway operator token' -AsSecureString
        $env:GATEWAY_MCP_TOKEN = [System.Net.NetworkCredential]::new('', $Secret).Password
    }
    if (-not $env:GATEWAY_MCP_TOKEN) { throw 'Gateway operator token is required.' }
    $env:GATEWAY_API_URL = $GatewayUrl
    if ($DataDir) { $env:XIAOZHI_DATA_DIR = (Resolve-Path -LiteralPath $DataDir).Path }
    Push-Location $Checkout
    try {
        & $Python main.py --protocol websocket
        if ($LASTEXITCODE -ne 0) { throw "XiaoZhi exited with code $LASTEXITCODE." }
    } finally { Pop-Location }
} finally {
    $env:GATEWAY_MCP_TOKEN = $PreviousToken
    $env:GATEWAY_API_URL = $PreviousUrl
    $env:XIAOZHI_DATA_DIR = $PreviousData
}
