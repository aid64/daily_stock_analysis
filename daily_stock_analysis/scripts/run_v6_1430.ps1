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
if ((Test-Path $LogFile) -and ((Get-Item $LogFile).Length -gt 5MB)) {
    Move-Item -Force $LogFile ($LogFile + ".old")
}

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

$py = "C:\WINDOWS\py.exe"
if (-not (Test-Path $py)) { $py = "py" }

$Ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Write-LogLine "=== $Ts START DSA_V6_CrossAsset_1430 (paper-verify) ==="

Set-Location $ProjectRoot
# Silent paper-tracking mode by default (updates B1/C/benchmark paper ledger without Feishu order prompts); add --send for live alerts
$Output = & $py (Join-Path $ScriptDir "run_v6_daily_1430.py") --paper-ledger 2>&1
$ExitCode = $LASTEXITCODE
if ($Output) {
    foreach ($line in $Output) {
        Write-LogLine ($line.ToString())
    }
}

$TsEnd = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Write-LogLine "=== $TsEnd END exit=$ExitCode ==="
exit $ExitCode
