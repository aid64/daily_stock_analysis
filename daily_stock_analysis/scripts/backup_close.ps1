# ============================================================
# backup_close.ps1 - DSA_Ledger_CloseBackup scheduled-task wrapper
#
# Post-close full backup into data\backups_close\<date>\ (separate from
# the 08:30 data\backups root), plus rolling SHA-256 quant snapshot
# backup into data\backups_close\quant\<date>\. Reuses backup_ledger.py
# and backup_quant_snapshot.py verification and retention.
# Keep this file ASCII-only (PowerShell 5.1 encoding caveat).
# ============================================================
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogFile     = Join-Path $ProjectRoot "logs\backup_close.log"
$BackupPy    = Join-Path $PSScriptRoot "backup_close.py"
$QuantPy     = Join-Path $PSScriptRoot "backup_quant_snapshot.py"
$CloseRoot   = Join-Path $ProjectRoot "data\backups_close"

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

function Wait-UpstreamTasks([string[]]$TaskNames, [int]$MaxWaitSec = 240, [int]$PollSec = 5) {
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
            Write-LogLine "$ts close-backup waiting for upstream: $($running -join ',')"
        }
        Start-Sleep -Seconds $PollSec
        $waited += $PollSec
    }
    if ($waited -gt 0) {
        $ts = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
        Write-LogLine "$ts close-backup resumed after ${waited}s"
    }
}

[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$py = "C:\WINDOWS\py.exe"
if (-not (Test-Path $py)) { $py = "py" }

New-Item -ItemType Directory -Force -Path (Split-Path $LogFile) | Out-Null
$stamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
Write-LogLine "$stamp close-backup start"

# On wake-from-sleep bursts, wait for v6 14:25 and Deck Close to finish writing
# today's final ledgers before capturing the post-close backup.
Wait-UpstreamTasks -TaskNames @("DSA_V6_CrossAsset_1430", "DSA_Deck_Close") -MaxWaitSec 240 -PollSec 5

$ErrorActionPreference = "Continue"
& $py $BackupPy --retention 3 2>&1 |
    ForEach-Object { Write-LogLine "$_" }
$code = $LASTEXITCODE
if ($code -eq 0 -and (Test-Path $QuantPy)) {
    & $py $QuantPy --destination $CloseRoot --retention 2 2>&1 |
        ForEach-Object { Write-LogLine "$_" }
    $code = $LASTEXITCODE
}
$ErrorActionPreference = "Stop"

$endStamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
Write-LogLine "$endStamp close-backup exit=$code"
exit $code
