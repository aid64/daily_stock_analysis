# ============================================================
# morning_check.ps1 - DSA weekday pre-market check wrapper
# ASCII-only: PowerShell 5.1 reads BOM-less UTF-8 as ANSI on
# zh-CN systems (see backup_ledger.ps1).
# ============================================================
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogFile     = Join-Path $ProjectRoot "logs\morning_check_task.log"
$CheckPy     = Join-Path $PSScriptRoot "morning_check.py"

function Write-LogLine([string]$Line) {
    for ($i = 0; $i -lt 5; $i++) {
        try {
            Add-Content -Path $LogFile -Value $Line -Encoding UTF8 -ErrorAction Stop
            return
        } catch {
            Start-Sleep -Milliseconds 150
        }
    }
}

function Wait-UpstreamTasks([string[]]$TaskNames, [int]$MaxWaitSec = 90, [int]$PollSec = 3) {
    $waited = 0
    while ($waited -lt $MaxWaitSec) {
        $running = @()
        foreach ($name in $TaskNames) {
            try {
                $t = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
                if ($t -and $t.State -eq "Running") {
                    $running += $name
                }
            } catch {}
        }
        if ($running.Count -eq 0) {
            break
        }
        if ($waited -eq 0) {
            $ts = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
            Write-LogLine "$ts morning-check waiting for upstream: $($running -join ',')"
        }
        Start-Sleep -Seconds $PollSec
        $waited += $PollSec
    }
    if ($waited -gt 0) {
        $ts = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
        Write-LogLine "$ts morning-check resumed after ${waited}s"
    }
}

if ((Test-Path $LogFile) -and ((Get-Item $LogFile).Length -gt 5MB)) {
    Move-Item -Force $LogFile ($LogFile + ".old")
}

$stamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
New-Item -ItemType Directory -Force -Path (Split-Path $LogFile) | Out-Null
Write-LogLine "$stamp morning-check start"

# On wake-from-sleep bursts, DSA_Ledger_Backup (08:30) and DSA_Deck_Morning (08:45)
# fire together; wait briefly so morning_check never inspects a half-written DB copy.
Wait-UpstreamTasks -TaskNames @("DSA_Ledger_Backup") -MaxWaitSec 90 -PollSec 3

$ErrorActionPreference = "Continue"
Set-Location $ProjectRoot
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\WINDOWS\py.exe"
if (-not (Test-Path $py)) { $py = "py" }

& $py $CheckPy 2>&1 |
    ForEach-Object { Write-LogLine "$_" }
$code = $LASTEXITCODE

$ErrorActionPreference = "Stop"
$endStamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
Write-LogLine "$endStamp morning-check exit=$code"
exit $code
