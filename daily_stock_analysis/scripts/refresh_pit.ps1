# ============================================================
# refresh_pit.ps1 - PIT tail refresh wrapper (active daily / full weekly)
# ASCII-only (PowerShell 5.1 reads BOM-less UTF-8 as ANSI on zh-CN).
# ============================================================
param(
    [ValidateSet("active","full")][string]$Scope = "active"
)
$ErrorActionPreference = "Stop"
$ProjectRoot = "D:\daily_stock_analysis\daily_stock_analysis"
$QuantRoot   = "D:\daily_stock_analysis\quant_research"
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
    # 2026-11-27 修：原实现只在 tail 完全成功（exit=0）时才 assemble。
    # 但 tail 是「逐只滚动更新」，部分券失败时它仍已成功写入大量新行：
    # 11-26 实测 212 只更新到 11-26、106 只活跃券取数失败 → exit=1 →
    # assemble 被整步跳过 → convertible_pit.parquet 永远停在 11-25，
    # 而审计读的是 parquet，于是「PIT 新鲜度」连续 WARN、E/H 拿不到新数据。
    # 只要 tail 有进展（exit 0 或 1，1 仅表示部分活跃券失败），就应当 assemble，
    # 把已写入 CSV 的新行落到 parquet；退出码仍如实传播，供告警与下轮重试。
    if ($code -eq 0 -or $code -eq 1) {
        & $py $AssemblePy --assemble-only --start 2018 2>&1 |
            ForEach-Object { Add-Content -Path $LogFile -Value "$_" -Encoding UTF8 }
        $assembleCode = $LASTEXITCODE
        if ($assembleCode -ne 0) {
            Add-Content -Path $LogFile -Value "assemble 失败 exit=$assembleCode（tail exit=$code）" -Encoding UTF8
            $code = $assembleCode
        }
    }
}
finally {
    [void][Win32.PitPower]::SetThreadExecutionState($ES_CONTINUOUS)
}

$endStamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss"
Add-Content -Path $LogFile -Value "$endStamp pit-refresh exit=$code"
exit $code
