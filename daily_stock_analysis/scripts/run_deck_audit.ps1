# ============================================================
# run_deck_audit.ps1 - DSA_Deck_Audit scheduled-task wrapper
#
# Post-close audit: snapshot the close-state ledger, then run
# compare_deck_audit.py and append its UTF-8 output to
# logs/compare_deck_audit.log. The live ledger is never written and no
# notifications are sent. Exit code is propagated to Task Scheduler.
#
# Keep this file ASCII-only (PowerShell 5.1 reads BOM-less UTF-8
# as ANSI/GBK on zh-CN systems; see backup_ledger.ps1).
# ============================================================
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogFile     = Join-Path $ProjectRoot "logs\compare_deck_audit.log"
$AuditPy     = Join-Path $PSScriptRoot "compare_deck_audit.py"
$LogDir      = Split-Path -Parent $LogFile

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

function Wait-UpstreamTasks([string[]]$TaskNames, [int]$MaxWaitSec = 300, [int]$PollSec = 5) {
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
            Write-LogLine "$ts audit waiting for upstream: $($running -join ',')"
        }
        Start-Sleep -Seconds $PollSec
        $waited += $PollSec
    }
    if ($waited -gt 0) {
        $ts = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
        Write-LogLine "$ts audit resumed after ${waited}s"
    }
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$py = "C:\WINDOWS\py.exe"
if (-not (Test-Path $py)) { $py = "py" }

$stamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
Write-LogLine "$stamp audit start"

# On wake-from-sleep bursts, wait for Deck Close, v6 14:25, and CloseBackup to
# finish writing today's ledgers/backups before taking the postclose snapshot.
Wait-UpstreamTasks -TaskNames @("DSA_V6_CrossAsset_1430", "DSA_Deck_Close", "DSA_Ledger_CloseBackup") -MaxWaitSec 300 -PollSec 5

# Post-close ledger snapshot: the 08:30 full backup predates the 15:00 close.
# Keep a small, validated copy of the close-state ledger without touching the
# live file or overwriting the morning backup. Retain 30 daily snapshots.
$RepoRoot    = Split-Path -Parent $ProjectRoot
$Ledger      = Join-Path $RepoRoot ".scratch\dsa-strategy-validation\compare_strategies.json"
$SnapDir     = Join-Path $RepoRoot ".scratch\dsa-strategy-validation\postclose"
$SnapPath    = Join-Path $SnapDir ("compare_strategies." + (Get-Date -Format "yyyyMMdd") + ".json")
$snapStamp   = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
try {
    if (Test-Path $Ledger) {
        New-Item -ItemType Directory -Path $SnapDir -Force | Out-Null
        $SnapTmp = "$SnapPath.tmp"
        Copy-Item -LiteralPath $Ledger -Destination $SnapTmp -Force
        # Native stderr (invalid JSON traceback) must not become a terminating
        # error before $LASTEXITCODE is read; log INVALID_LEDGER instead.
        $ErrorActionPreference = "Continue"
        & $py -c "import json,sys; json.load(open(sys.argv[1],encoding='utf-8'))" $SnapTmp 2>&1 | Out-Null
        $snapValid = ($LASTEXITCODE -eq 0)
        $ErrorActionPreference = "Stop"
        if ($snapValid) {
            Move-Item -LiteralPath $SnapTmp -Destination $SnapPath -Force
            # Copy-Item preserves the source ledger mtime; the audit's
            # "after 15:00" check needs the actual snapshot time.
            (Get-Item -LiteralPath $SnapPath).LastWriteTime = Get-Date
            $SnapHash = (Get-FileHash -Algorithm SHA256 $SnapPath).Hash.ToLower()
            Write-LogLine "$snapStamp postclose snapshot=$SnapPath sha256=$SnapHash"
            Get-ChildItem -Path $SnapDir -Filter "compare_strategies.*.json" |
                Sort-Object LastWriteTime |
                Select-Object -SkipLast 30 |
                Remove-Item -Force
        } else {
            Remove-Item -LiteralPath $SnapTmp -Force -ErrorAction SilentlyContinue
            Write-LogLine "$snapStamp postclose snapshot=INVALID_LEDGER"
        }
    } else {
        Write-LogLine "$snapStamp postclose snapshot=NO_LEDGER"
    }
} catch {
    Write-LogLine "$snapStamp postclose snapshot=ERROR $($_.Exception.Message)"
}

# Audit prints Chinese to stdout; PowerShell 5.1 decodes native output
# with the console codepage (GBK here), so force UTF-8 before the pipe.
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

# Keep the native pipe alive on stderr and use $LASTEXITCODE as the criterion.
$ErrorActionPreference = "Continue"
& $py -X utf8 $AuditPy 2>&1 |
    ForEach-Object { Write-LogLine "$_" }
$code = $LASTEXITCODE
$ErrorActionPreference = "Stop"

$endStamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
Write-LogLine "$endStamp audit exit=$code"

# Best-effort Feishu alert on FAIL; never change the audit exit code.
if ($code -ne 0) {
    & $py -X utf8 (Join-Path $PSScriptRoot "notify_deck_audit_fail.py") 2>&1 |
        ForEach-Object { Write-LogLine "$endStamp $($_)" }
}
exit $code
