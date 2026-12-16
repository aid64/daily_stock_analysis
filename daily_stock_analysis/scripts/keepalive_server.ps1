# ============================================================
# keepalive_server.ps1 - DSA server watchdog (audit item 10 fix)
# ============================================================
# Background: the account-centre system is only as available as the server
# process, which has been a known single point of failure for weeks
# (2026-09-18: a whole trading day lost its decision package that way).
# Usage: invoked by a Windows scheduled task every 10 minutes (registration
# command in docs/REFACTOR-PLAN-STRATEGY-CENTRIC.md S0.5); can also be run
# by hand. Behaviour: probe the port (2s timeout) and only start the server
# when it is down, so duplicate starts are avoided; the launch uses a hidden
# window and leaves a trail in logs/keepalive.log.
# server; observed duplicate at 02:01 when a manual and scheduled run raced.
# ============================================================

$ErrorActionPreference = "Stop"
# Avoid LiteLLM's import-time remote cost-map fetch (2026-10-28 23:51: the
# server process started immediately but did not bind port 8000 within 60s
# because the fetch stalled on a weak network). The bundled local map is
# sufficient for runtime pricing; set False explicitly if fresh costs matter.
$env:LITELLM_LOCAL_MODEL_COST_MAP = "True"
# Agent shells (Qoder/other) may inject [::1] into NO_PROXY; httpx/LiteLLM
# parses it as an invalid port ':1]' and every LLM call fails. Also bypass
# dead/overseas local proxies for domestic CN & Feishu endpoints so Feishu
# push/stream and domestic feeds stay online when a local proxy is stopped.
$cnDirectNoProxy = @(
    'localhost', '127.0.0.1', '::1',
    'open.feishu.cn', '.feishu.cn', 'feishu.cn',
    'qt.gtimg.cn', 'api.waditu.com', '.waditu.com',
    '.eastmoney.com', 'hq.sinajs.cn'
)
$noProxyList = New-Object System.Collections.Generic.List[string]
$noProxySeen = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
foreach ($item in @($env:NO_PROXY -split ',') + $cnDirectNoProxy) {
    $trimmed = $item.Trim()
    if (-not $trimmed) { continue }
    if ($trimmed -match '^\[.*\]$') { continue }
    if ($noProxySeen.Add($trimmed)) {
        $noProxyList.Add($trimmed)
    }
}
$env:NO_PROXY = ($noProxyList -join ',')
$Port = 8000
$ProjectRoot = Split-Path -Parent $PSScriptRoot   # scripts/ parent = daily_stock_analysis/
$LogFile = Join-Path $ProjectRoot "logs\keepalive.log"

function Test-ServerAlive {
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $task = $client.ConnectAsync("127.0.0.1", $Port)
        if ($task.Wait(2000) -and $client.Connected) {
            $client.Close()
            return $true
        }
        $client.Close()
        return $false
    } catch {
        return $false
    }
}

function Get-ServerProcesses {
    try {
        return @(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object {
            $_.CommandLine -and $_.CommandLine -match 'main\.py\s+--serve'
        })
    } catch {
        return @()
    }
}

function Wait-ForPort {
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 2
        if (Test-ServerAlive) { return $true }
    }
    return $false
}

function Send-FailureAlert([string]$Reason) {
    $now = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
    Add-Content -Path $LogFile -Value "$now keepalive FAILED: $Reason"
    $py = "C:\WINDOWS\py.exe"
    if (-not (Test-Path $py)) { $py = "py" }
    $dedup = "keepalive_fail_" + (Get-Date -Format "yyyyMMdd")
    $notifyCode = "import sys; sys.path.insert(0, r'" + $ProjectRoot + "'); from src.notification import NotificationService; NotificationService().send('DSA server keepalive: server not listening on port $Port', route_type='system_error', dedup_key='$dedup')"
    Set-Location $ProjectRoot
    # Native stderr must not become a terminating NativeCommandError before
    # the notification completes; the alert is best-effort and exit stays 1.
    $ErrorActionPreference = "Continue"
    & $py -c $notifyCode 2>&1 | ForEach-Object { Add-Content -Path $LogFile -Value "$_" -Encoding UTF8 }
    $notifyExit = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    $now = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
    Add-Content -Path $LogFile -Value "$now notify exit=$notifyExit"
}

if (Test-ServerAlive) {
    exit 0
}

try {
    New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot "logs") | Out-Null
    $stamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
    $existing = @(Get-ServerProcesses)
    if ($existing.Count -gt 0) {
        $pids = ($existing | ForEach-Object { $_.ProcessId }) -join ","
        Add-Content -Path $LogFile -Value "$stamp port $Port down but server process exists (pid=$pids) - waiting for startup"
        if (Wait-ForPort) {
            $now = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
            Add-Content -Path $LogFile -Value "$now existing server healthy (port $Port)"
            exit 0
        }
        Send-FailureAlert "existing server process did not listen after 180s (pid=$pids)"
        exit 1
    }

    Add-Content -Path $LogFile -Value "$stamp port $Port down - starting server"
    Start-Process -FilePath "py" -ArgumentList "main.py", "--serve" `
        -WorkingDirectory $ProjectRoot -WindowStyle Hidden
    $now = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
    Add-Content -Path $LogFile -Value "$now start issued (py main.py --serve)"
    if (Wait-ForPort) {
        $now = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
        Add-Content -Path $LogFile -Value "$now start healthy (port $Port)"
        exit 0
    }
    Send-FailureAlert "port $Port not listening after 180s after start"
    exit 1
} catch {
    $now = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
    Add-Content -Path $LogFile -Value "$now keepalive FAILED: $($_.Exception.Message)"
    exit 1
}
