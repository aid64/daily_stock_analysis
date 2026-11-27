
param(
    [ValidateSet('day','night','status')][string]$Mode = 'day'
)

$ErrorActionPreference = 'SilentlyContinue'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $ProjectRoot 'logs'
$LogFile = Join-Path $LogDir 'power_daytime.log'

function Grab($lines) {
    $vals = @()
    foreach ($l in $lines) {
        $t = [string]$l
        $ms = [regex]::Matches($t, '0x([0-9a-fA-F]{1,8})')
        foreach ($m in $ms) { $vals += $m.Groups[1].Value }
    }
    if ($vals.Count -ge 2) { return ($vals[$vals.Count - 2] + '/' + $vals[$vals.Count - 1]) }
    if ($vals.Count -eq 1) { return ($vals[0] + '/-') }
    return '-/-'
}

if ($Mode -eq 'status') {
    foreach ($l in (powercfg /list)) {
        $s = [string]$l
        if ($s -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
            $g = $Matches[1]
            $v = Grab (powercfg /q $g SUB_VIDEO VIDEOIDLE)
            $sl = Grab (powercfg /q $g SUB_SLEEP STANDBYIDLE)
            $lid = Grab (powercfg /q $g SUB_BUTTONS LIDACTION)
            Write-Output ('ROW|' + $g + '|' + $v + '|' + $sl + '|' + $lid)
        }
    }
    exit 0
}

if ((Test-Path $LogFile) -and ((Get-Item $LogFile).Length -gt 1MB)) {
    Move-Item -Force $LogFile ($LogFile + '.old')
}
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$stamp = Get-Date -Format 'yyyy-MM-ddTHH:mm:ss'
Add-Content -Path $LogFile -Value ($stamp + ' power-daytime start mode=' + $Mode)

$effective = $Mode
if ($Mode -eq 'day') {
    $dow = (Get-Date).DayOfWeek
    if ($dow -eq 'Saturday' -or $dow -eq 'Sunday') {
        $effective = 'night'
        Add-Content -Path $LogFile -Value ($stamp + ' day-mode skipped on weekend, effective=night')
    }
}

if ($effective -eq 'day') {
    $sleepAc = 0
    $videoAc = 0
    $videoDc = 0
    $lidAc = 0
}
else {
    $sleepAc = 1200
    $videoAc = 300
    $videoDc = 7200
    $lidAc = 00000000
}

$schemes = @()
foreach ($l in (powercfg /list)) {
    $s = [string]$l
    if ($s -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
        $schemes += $Matches[1]
    }
$schemes = @($schemes | Select-Object -Unique)
$listedCount = $schemes.Count
# Registry fallback: powercfg /list may not list hidden schemes, yet a hidden
$bs = [string][char]92
$proot = 'HKLM:' + $bs + 'SYSTEM' + $bs + 'CurrentControlSet' + $bs + 'Control' + $bs + 'Power' + $bs + 'User' + $bs + 'PowerSchemes'
$extraAdded = 0
foreach ($c in (Get-ChildItem -Path $proot -ErrorAction SilentlyContinue)) {
    $g = [string]$c.PSChildName
    if ($schemes -contains $g) { continue }
    $pf = $proot + $bs + $g + $bs + '238c9fa8-0aad-41ed-83f4-97be242c8f20' + $bs + '29f6c1db-86da-48c5-9fdb-f2b67b1f44da'
    $vf = Get-ItemProperty -Path $pf -ErrorAction SilentlyContinue
    if ($null -eq $vf) { continue }
    if ($null -eq $vf.ACSettingIndex) { continue }
    $schemes += $g
    $extraAdded = $extraAdded + 1
}
}

$failed = 0
$lidFailed = 0
$applied = 0
$verified = 0
foreach ($g in $schemes) {
    $okThis = $true
    powercfg /setacvalueindex $g SUB_SLEEP STANDBYIDLE $sleepAc | Out-Null
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1; $okThis = $false }
    powercfg /setacvalueindex $g SUB_VIDEO VIDEOIDLE $videoAc | Out-Null
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1; $okThis = $false }
    powercfg /setdcvalueindex $g SUB_VIDEO VIDEOIDLE $videoDc | Out-Null
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1; $okThis = $false }
    powercfg /setacvalueindex $g SUB_BUTTONS LIDACTION $lidAc | Out-Null
    if ($LASTEXITCODE -ne 0) { $lidFailed = $lidFailed + 1; $okThis = $false }
    if ($okThis) { $applied = $applied + 1 }
    $ps = $proot + $bs + $g + $bs + '238c9fa8-0aad-41ed-83f4-97be242c8f20' + $bs + '29f6c1db-86da-48c5-9fdb-f2b67b1f44da'
    $pl = $proot + $bs + $g + $bs + '4f971e89-eebd-4455-a8de-9e59040e7347' + $bs + '5ca83367-6e45-459f-a27b-476b1d01c936'
    $rs = Get-ItemProperty -Path $ps -ErrorAction SilentlyContinue
    $rl = Get-ItemProperty -Path $pl -ErrorAction SilentlyContinue
    if (($null -ne $rs) -and ($null -ne $rl) -and ([string]$rs.ACSettingIndex -eq [string]$sleepAc) -and ([string]$rl.ACSettingIndex -eq [string]$lidAc)) { $verified = $verified + 1 }
}
$act = ''
$al = (powercfg /getactivescheme | Select-Object -First 1)
if ([string]$al -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
    $act = $Matches[1]
}
if ($act) { powercfg /setactive $act | Out-Null }

$end = Get-Date -Format 'yyyy-MM-ddTHH:mm:ss'
Add-Content -Path $LogFile -Value ($end + ' power-daytime mode=' + $Mode + ' effective=' + $effective + ' schemes=' + $applied + ' listed=' + $listedCount + ' extra=' + $extraAdded + ' verified=' + $verified + ' failed=' + $failed + ' lid_failed=' + $lidFailed)

if ($failed -gt 0 -or $lidFailed -gt 0) { exit 1 }
exit 0
