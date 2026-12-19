# ============================================================
# refresh_pit.ps1 - PIT tail refresh wrapper (active daily / full weekly)
# ASCII-only (PowerShell 5.1 reads BOM-less UTF-8 as ANSI on zh-CN).
# ============================================================
param(
    [ValidateSet("active","full")][string]$Scope = "active"
)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$QuantRoot   = Join-Path (Split-Path -Parent $ProjectRoot) "quant_research"
$LogFile     = Join-Path $ProjectRoot "logs\pit_refresh.log"
$TailPy      = Join-Path $QuantRoot "scripts\update_pit_tail.py"
$AssemblePy  = Join-Path $QuantRoot "scripts\build_pit_snapshot.py"

if ((Test-Path $LogFile) -and ((Get-Item $LogFile).Length -gt 5MB)) {
    Move-Item -Force $LogFile ($LogFile + ".old")
}
$stamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
New-Item -ItemType Directory -Force -Path (Split-Path $LogFile) | Out-Null
Add-Content -Path $LogFile -Value "$stamp pit-refresh start scope=$Scope"

$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\WINDOWS\py.exe"
if (-not (Test-Path $py)) { $py = "py" }

Add-Type -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' `
    -Name PitPower -Namespace Win32 | Out-Null
$ES_CONTINUOUS = [uint32]2147483648
$ES_SYSTEM_REQUIRED = [uint32]1
[void][Win32.PitPower]::SetThreadExecutionState([uint32]($ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED))

$code = 1
try {
    # Python logging writes INFO to stderr; Stop would turn native stderr
    # into a terminating NativeCommandError before $LASTEXITCODE is read.
    $ErrorActionPreference = "Continue"
    Set-Location $QuantRoot
    if ($Scope -eq "full") {
        & $py $TailPy --time-budget 9000 2>&1 |
            ForEach-Object { Add-Content -Path $LogFile -Value "$_" -Encoding UTF8 }
    }
    else {
        & $py $TailPy --active-only --time-budget 2700 2>&1 |
            ForEach-Object { Add-Content -Path $LogFile -Value "$_" -Encoding UTF8 }
    }
    $code = $LASTEXITCODE
    # 2026-11-27 fix: the original only ran assemble when tail fully succeeded
    # (exit=0). tail updates instrument by instrument, so a partial failure still
    # leaves many freshly written rows behind: on 11-26, 212 instruments updated
    # through 11-26 while 106 active ones failed to fetch -> exit=1 -> assemble
    # was skipped entirely -> convertible_pit.parquet stayed at 11-25. The audit
    # reads the parquet, so "PIT freshness" warned every day and E/H never saw
    # new data. As long as tail made progress (exit 0 or 1, where 1 only means
    # some active instruments failed) assemble must run, persisting the rows that
    # did land. The exit code still propagates so alerting and retry keep working.
    #
    # NOTE: keep this file ASCII-only. PowerShell 5.1 on zh-CN reads BOM-less
    # UTF-8 as ANSI; a previous edit put CJK comments here and the parser then
    # reported "Missing closing }" and "Try statement is missing its Catch or
    # Finally block", so the script stopped running entirely and PIT went stale.
    if ($code -eq 0 -or $code -eq 1) {
        & $py $AssemblePy --assemble-only --start 2018 2>&1 |
            ForEach-Object { Add-Content -Path $LogFile -Value "$_" -Encoding UTF8 }
        $assembleCode = $LASTEXITCODE
        if ($assembleCode -ne 0) {
            Add-Content -Path $LogFile -Value "assemble failed exit=$assembleCode (tail exit=$code)" -Encoding UTF8
            $code = $assembleCode
        }
        else {
            $ExportPlanPy = Join-Path $QuantRoot "scripts\run_paper_tracking.py"
            if (Test-Path $ExportPlanPy) {
                & $py $ExportPlanPy --export-plan 2>&1 |
                    ForEach-Object { Add-Content -Path $LogFile -Value "$_" -Encoding UTF8 }
            }
        }
    }
}
finally {
    [void][Win32.PitPower]::SetThreadExecutionState($ES_CONTINUOUS)
}

$endStamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
Add-Content -Path $LogFile -Value "$endStamp pit-refresh exit=$code"
exit $code
