param(
    [ValidateSet('day','night','status')][string]$Mode = 'day'
)

$ErrorActionPreference = 'SilentlyContinue'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $ProjectRoot 'logs'
$LogFile = Join-Path $LogDir 'power_daytime.log'

$subSleep = '238c9fa8-0aad-41ed-83f4-97be242c8f20'
$guidStandby = '29f6c1db-86da-48c5-9fdb-f2b67b1f44da'
$guidUnattend = '7bc4a2f9-d8fc-4469-b07b-33eb785aaca0'
$guidHibernate = '9d7815a6-7ee4-497e-8888-515a05f02364'
$guidRtcWake = 'bd3b718a-0680-4d9d-8ab2-e1d2b4ac806d'
$subVideo = '7516b95f-f776-4464-8c53-06167f40cc99'
$guidVideo = '3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e'
$subButtons = '4f971e89-eebd-4455-a8de-9e59040e7347'
$guidLid = '5ca83367-6e45-459f-a27b-476b1d01c936'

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
            $v = Grab (powercfg /qh $g $subVideo $guidVideo)
            $sl = Grab (powercfg /qh $g $subSleep $guidStandby)
            $un = Grab (powercfg /qh $g $subSleep $guidUnattend)
            $hb = Grab (powercfg /qh $g $subSleep $guidHibernate)
            $rt = Grab (powercfg /qh $g $subSleep $guidRtcWake)
            $lid = Grab (powercfg /qh $g $subButtons $guidLid)
            Write-Output ('ROW|' + $g + '|video=' + $v + '|sleep=' + $sl + '|unattend=' + $un + '|hiber=' + $hb + '|rtcwake=' + $rt + '|lid=' + $lid)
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
    $sleepDc = 0
    $unattendAc = 0
    $unattendDc = 0
    $hiberAc = 0
    $hiberDc = 14400
    $rtcAc = 1
    $rtcDc = 1
    $videoAc = 0
    $videoDc = 0
    $lidAc = 0
    $lidDc = 0
}
else {
    $sleepAc = 1200
    $sleepDc = 1800
    $unattendAc = 300
    $unattendDc = 300
    $hiberAc = 10800
    $hiberDc = 10800
    $rtcAc = 1
    $rtcDc = 1
    $videoAc = 300
    $videoDc = 300
    $lidAc = 0
    $lidDc = 1
}

$schemes = @()
foreach ($l in (powercfg /list)) {
    $s = [string]$l
    if ($s -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
        $schemes += $Matches[1]
    }
}
$schemes = @($schemes | Select-Object -Unique)
$listedCount = $schemes.Count
# Registry fallback: powercfg /list may not list hidden schemes
$bs = [string][char]92
$proot = 'HKLM:' + $bs + 'SYSTEM' + $bs + 'CurrentControlSet' + $bs + 'Control' + $bs + 'Power' + $bs + 'User' + $bs + 'PowerSchemes'
$extraAdded = 0
foreach ($c in (Get-ChildItem -Path $proot -ErrorAction SilentlyContinue)) {
    $g = [string]$c.PSChildName
    if ($schemes -contains $g) { continue }
    $pf = $proot + $bs + $g + $bs + $subSleep + $bs + $guidStandby
    $vf = Get-ItemProperty -Path $pf -ErrorAction SilentlyContinue
    if ($null -eq $vf) { continue }
    if ($null -eq $vf.ACSettingIndex) { continue }
    $schemes += $g
    $extraAdded = $extraAdded + 1
}

function Set-AcDc($schemeGuid, $subGuid, $settingGuid, $acVal, $dcVal) {
    $ok = $true
    powercfg /setacvalueindex $schemeGuid $subGuid $settingGuid $acVal | Out-Null
    if ($LASTEXITCODE -ne 0) { $ok = $false }
    powercfg /setdcvalueindex $schemeGuid $subGuid $settingGuid $dcVal | Out-Null
    if ($LASTEXITCODE -ne 0) { $ok = $false }
    return $ok
}

$failed = 0
$lidFailed = 0
$applied = 0
$verified = 0
foreach ($g in $schemes) {
    $okThis = $true
    if (-not (Set-AcDc $g $subSleep $guidStandby $sleepAc $sleepDc)) { $failed = $failed + 1; $okThis = $false }
    if (-not (Set-AcDc $g $subSleep $guidUnattend $unattendAc $unattendDc)) { $failed = $failed + 1; $okThis = $false }
    if (-not (Set-AcDc $g $subSleep $guidHibernate $hiberAc $hiberDc)) { $failed = $failed + 1; $okThis = $false }
    if (-not (Set-AcDc $g $subSleep $guidRtcWake $rtcAc $rtcDc)) { $failed = $failed + 1; $okThis = $false }
    if (-not (Set-AcDc $g $subVideo $guidVideo $videoAc $videoDc)) { $failed = $failed + 1; $okThis = $false }
    if (-not (Set-AcDc $g $subButtons $guidLid $lidAc $lidDc)) { $lidFailed = $lidFailed + 1; $okThis = $false }
    if ($okThis) { $applied = $applied + 1 }

    $ps = $proot + $bs + $g + $bs + $subSleep + $bs + $guidStandby
    $pu = $proot + $bs + $g + $bs + $subSleep + $bs + $guidUnattend
    $pr = $proot + $bs + $g + $bs + $subSleep + $bs + $guidRtcWake
    $pl = $proot + $bs + $g + $bs + $subButtons + $bs + $guidLid
    $rs = Get-ItemProperty -Path $ps -ErrorAction SilentlyContinue
    $ru = Get-ItemProperty -Path $pu -ErrorAction SilentlyContinue
    $rr = Get-ItemProperty -Path $pr -ErrorAction SilentlyContinue
    $rl = Get-ItemProperty -Path $pl -ErrorAction SilentlyContinue
    if (($null -ne $rs) -and ($null -ne $ru) -and ($null -ne $rr) -and ($null -ne $rl) -and
        ([string]$rs.ACSettingIndex -eq [string]$sleepAc) -and ([string]$rs.DCSettingIndex -eq [string]$sleepDc) -and
        ([string]$ru.ACSettingIndex -eq [string]$unattendAc) -and ([string]$ru.DCSettingIndex -eq [string]$unattendDc) -and
        ([string]$rr.ACSettingIndex -eq [string]$rtcAc) -and ([string]$rr.DCSettingIndex -eq [string]$rtcDc) -and
        ([string]$rl.ACSettingIndex -eq [string]$lidAc) -and ([string]$rl.DCSettingIndex -eq [string]$lidDc)) {
        $verified = $verified + 1
    }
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
