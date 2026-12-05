$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir "v6_1430.log"
$Ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -Path $LogFile -Value "=== $Ts START DSA_V6_CrossAsset_1430 (paper-verify) ===" -Encoding UTF8

Set-Location $ProjectRoot
# Silent paper-tracking mode by default (updates B1/C/benchmark paper ledger without Feishu order prompts); add --send for live alerts
$Output = & py (Join-Path $ScriptDir "run_v6_daily_1430.py") --paper-ledger 2>&1
$ExitCode = $LASTEXITCODE
if ($Output) {
    $Output | ForEach-Object { $_.ToString() } | Add-Content -Path $LogFile -Encoding UTF8
}

$TsEnd = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -Path $LogFile -Value "=== $TsEnd END exit=$ExitCode ===" -Encoding UTF8
exit $ExitCode
