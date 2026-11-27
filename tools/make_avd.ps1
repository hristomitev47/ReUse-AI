# Creates a dedicated Android Virtual Device "ReUseAI_Phone" (config only - no data is copied from other AVDs).
# Hardware settings are taken from your first existing AVD so the same system image is reused.
# The emulator creates the disk images itself on first boot. Existing AVDs are never modified.
param([string]$Name = 'ReUseAI_Phone')

$avdHome = Join-Path $env:USERPROFILE '.android\avd'
$ini = Join-Path $avdHome "$Name.ini"
if (Test-Path $ini) { Write-Host "[i] AVD $Name already exists."; exit 0 }

$src = Get-ChildItem $avdHome -Filter *.ini | Where-Object { $_.BaseName -ne $Name } | Select-Object -First 1
if (-not $src) { Write-Host '[ERROR] No existing AVD to take the system image from. Create one in Android Studio first.'; exit 1 }

$srcPath = (Get-Content $src.FullName | Where-Object { $_ -like 'path=*' } | Select-Object -First 1).Substring(5)
$srcCfg = Join-Path $srcPath 'config.ini'
if (-not (Test-Path $srcCfg)) { Write-Host "[ERROR] config.ini not found in $srcPath"; exit 1 }

$dir = Join-Path $avdHome "$Name.avd"
New-Item -ItemType Directory -Force $dir | Out-Null
$cfg = Get-Content $srcCfg | ForEach-Object {
    if ($_ -like 'AvdId=*') { "AvdId=$Name" }
    elseif ($_ -like 'avd.ini.displayname=*') { 'avd.ini.displayname=ReUse AI Phone' }
    elseif ($_ -like 'fastboot.forceColdBoot=*') { 'fastboot.forceColdBoot=yes' }
    else { $_ }
}
Set-Content -Path (Join-Path $dir 'config.ini') -Value $cfg -Encoding ascii

$target = (Get-Content $src.FullName | Where-Object { $_ -like 'target=*' } | Select-Object -First 1)
@("avd.ini.encoding=UTF-8", "path=$dir", "path.rel=avd\$Name.avd", $target) | Set-Content $ini -Encoding ascii
Write-Host "[OK] Created AVD $Name (fresh, empty - separate from your other projects)."
