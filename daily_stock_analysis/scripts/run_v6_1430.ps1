$ErrorActionPreference = "Continue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir "v6_1430.log"
$Ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -Path $LogFile -Value "=== $Ts START DSA_V6_CrossAsset_1430 ===" -Encoding UTF8

Set-Location $ProjectRoot
& py (Join-Path $ScriptDir "run_v6_daily_1430.py") --send *>> $LogFile
$ExitCode = $LASTEXITCODE

$TsEnd = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -Path $LogFile -Value "=== $TsEnd END exit=$ExitCode ===" -Encoding UTF8
exit $ExitCode
