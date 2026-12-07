$ErrorActionPreference = 'Continue'
Write-Output '=== VB-AUDIO / VOICEMEETER FILES ==='
$dirs = @(
  "$env:APPDATA\VB-Audio",
  "$env:APPDATA\Voicemeeter",
  "$env:LOCALAPPDATA\VB-Audio",
  "$env:LOCALAPPDATA\Voicemeeter",
  "$env:PROGRAMDATA\VB-Audio",
  "$env:PROGRAMDATA\Voicemeeter",
  "$env:ProgramFiles\VB\Voicemeeter",
  ${env:ProgramFiles(x86)} + '\VB\Voicemeeter'
)
foreach ($d in $dirs) {
  if ([string]::IsNullOrWhiteSpace($d)) { continue }
  if (Test-Path $d) {
    Write-Output "DIR $d"
    Get-ChildItem $d -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
      Write-Output ("  {0}  {1}  {2}" -f $_.FullName, $_.Length, $_.LastWriteTime)
    }
  } else { Write-Output "MISSING $d" }
}

function Dump-RegTree($path) {
  if (-not (Test-Path $path)) { Write-Output "MISSING $path"; return }
  Get-ChildItem $path -Recurse -ErrorAction SilentlyContinue | ForEach-Object { $_ } | ForEach-Object { $_ }
  $items = @()
  $items += Get-Item $path -ErrorAction SilentlyContinue
  $items += Get-ChildItem $path -Recurse -ErrorAction SilentlyContinue
  foreach ($k in $items) {
    if (-not $k) { continue }
    Write-Output $k.Name
    foreach ($vn in $k.GetValueNames()) {
      $v = $k.GetValue($vn)
      $kind = $k.GetValueKind($vn)
      if ($v -is [byte[]]) {
        $u = [Text.Encoding]::Unicode.GetString($v) -replace '[^\x20-\x7E]', ' '
        $u = ($u -replace '\s+', ' ').Trim()
        $a = [Text.Encoding]::ASCII.GetString($v) -replace '[^\x20-\x7E]', ' '
        $a = ($a -replace '\s+', ' ').Trim()
        Write-Output ("  $vn ($kind $($v.Length)b) unicode=[$u] ascii=[$a]")
      } else {
        Write-Output ("  $vn ($kind) = $v")
      }
    }
  }
}

Write-Output ''
Write-Output '=== VB-AUDIO REGISTRY HKCU ==='
Dump-RegTree 'HKCU:\Software\VB-Audio'
Write-Output ''
Write-Output '=== VB-AUDIO REGISTRY HKLM ==='
Dump-RegTree 'HKLM:\SOFTWARE\VB-Audio'
Dump-RegTree 'HKLM:\SOFTWARE\WOW6432Node\VB-Audio'

Write-Output ''
Write-Output '=== VOICEMEETER TEXT SETTINGS (xml/ini/txt/cfg/json) ==='
foreach ($d in $dirs) {
  if ([string]::IsNullOrWhiteSpace($d) -or -not (Test-Path $d)) { continue }
  Get-ChildItem $d -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
    $_.Length -lt 2MB -and $_.Extension -match 'xml|ini|txt|cfg|json|presets|sts|config'
  } | ForEach-Object {
    Write-Output "---- $($_.FullName) ----"
    Get-Content -LiteralPath $_.FullName -ErrorAction SilentlyContinue
  }
}

Write-Output ''
Write-Output '=== MMDEVICES RENDER: names, DeviceState, properties ==='
# 1=ACTIVE 2=DISABLED 4=NOTPRESENT 8=UNPLUGGED
function StateName($s) {
  $parts = @()
  if ($s -band 1) { $parts += 'ACTIVE' }
  if ($s -band 2) { $parts += 'DISABLED' }
  if ($s -band 4) { $parts += 'NOTPRESENT' }
  if ($s -band 8) { $parts += 'UNPLUGGED' }
  if ($parts.Count) { return ($parts -join '+') } else { return "raw $s" }
}
$pkeyNames = @{
  '{a45c254e-df1c-4efd-8020-67d146a850e0},2'  = 'DEVPKEY_Device_DeviceDesc'
  '{a45c254e-df1c-4efd-8020-67d146a850e0},14' = 'DEVPKEY_Device_FriendlyName'
  '{026e516e-b814-414b-83cd-856d6fef4822},2'  = 'DEVPKEY_DeviceInterface_FriendlyName'
  '{b3f8fa53-0004-438e-9003-51a46e139bfc},6'  = 'DEVPKEY_Device_FriendlyName2'
  '{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},0'  = 'PKEY_AudioEndpoint_FormFactor'
  '{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},5'  = 'PKEY_AudioEndpoint_Disable_SysFx'
  '{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},6'  = 'PKEY_AudioEndpoint_Supports_EventDriven_Mode'
  '{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},7'  = 'PKEY_AudioEndpoint_JackSubType_or_unused'
  '{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},8'  = 'PKEY_AudioEndpoint_//8'
  '{f19f064d-082c-4e27-bc73-6882a1bb8e4c},0'  = 'PKEY_AudioEngine_DeviceFormat'
  '{e4870e26-3cc5-4cd2-ba46-ca0a9a70ed04},3'  = 'PKEY_AudioEngine_OEMFormat'
  '{b3f8fa53-0004-438e-9003-51a46e139bfc},17' = 'possible AllowExclusive'
}
$base = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render'
if (-not (Test-Path $base)) { Write-Output "MISSING $base" } else {
  Get-ChildItem $base -ErrorAction SilentlyContinue | ForEach-Object {
    $guid = $_.PSChildName
    $state = $null
    try { $state = (Get-ItemProperty $_.PSPath).DeviceState } catch { $state = "err $($_.Exception.Message)" }
    $propPath = Join-Path $_.PSPath 'Properties'
    $names = @()
    $propDump = @()
    if (Test-Path $propPath) {
      $pk = Get-Item $propPath
      foreach ($vn in $pk.GetValueNames()) {
        $label = $vn
        if ($pkeyNames.ContainsKey($vn.ToLower())) { $label = $vn + ' [' + $pkeyNames[$vn.ToLower()] + ']' }
        elseif ($pkeyNames.ContainsKey($vn)) { $label = $vn + ' [' + $pkeyNames[$vn] + ']' }
        try {
          $kind = $pk.GetValueKind($vn)
          $v = $pk.GetValue($vn)
        } catch {
          $propDump += "  PROP $label : ACCESS DENIED or $($_.Exception.Message)"
          continue
        }
        if ($v -is [string] -and $v -match 'Focusrite|Voicemeeter|VB-Audio|Speakers') { $names += $v }
        if ($v -is [byte[]]) {
          $u = [Text.Encoding]::Unicode.GetString($v) -replace '[^\x20-\x7E]', ''
          if ($u -match 'Focusrite|Voicemeeter|VB-Audio|Speakers') { $names += $u }
          $hex = ($v[0..([Math]::Min(31, $v.Length-1))] | ForEach-Object { $_.ToString('X2') }) -join ' '
          $propDump += "  PROP $label ($kind $($v.Length)b) hex=$hex text=$u"
        } else {
          $propDump += "  PROP $label ($kind) = $v"
          if ($v -is [string]) { }
        }
      }
    }
    $isInteresting = ($names -join ' ') -match 'Focusrite|Voicemeeter|VB-Audio' -or ($propDump -join ' ') -match 'Focusrite|Voicemeeter|VB-Audio'
    # Always print state line; full props only for interesting devices, plus any with errors
    $nameStr = if ($names) { ($names | Select-Object -Unique) -join ' | ' } else { '(name unread)' }
    Write-Output ("DEVICE $guid  DeviceState=$state (" + (StateName $state) + ")  name=$nameStr")
    if ($isInteresting) { $propDump | ForEach-Object { Write-Output $_ } }
  }
}

Write-Output ''
Write-Output '=== MMDEVICES CAPTURE (Focusrite/VB only, state) ==='
$cap = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture'
if (Test-Path $cap) {
  Get-ChildItem $cap -ErrorAction SilentlyContinue | ForEach-Object {
    $guid = $_.PSChildName
    $state = $null
    try { $state = (Get-ItemProperty $_.PSPath).DeviceState } catch {}
    $propPath = Join-Path $_.PSPath 'Properties'
    $blob = ''
    if (Test-Path $propPath) {
      $pk = Get-Item $propPath
      foreach ($vn in $pk.GetValueNames()) {
        try {
          $v = $pk.GetValue($vn)
          if ($v -is [string]) { $blob += ' ' + $v }
          elseif ($v -is [byte[]]) { $blob += ' ' + ([Text.Encoding]::Unicode.GetString($v) -replace '[^\x20-\x7E]', '') }
        } catch {}
      }
    }
    if ($blob -match 'Focusrite|Voicemeeter|VB-Audio') {
      Write-Output ("CAPTURE $guid  DeviceState=$state (" + (StateName $state) + ")  $blob")
    }
  }
}
