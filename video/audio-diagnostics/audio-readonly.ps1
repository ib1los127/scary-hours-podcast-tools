$ErrorActionPreference = 'Continue'
Write-Output '=== AUDIO PROBE (read-only) ==='
try {
  Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public class AudioProbe {
  [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
  class MMDeviceEnumeratorCom {}

  [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IMMDeviceEnumerator {
    void EnumAudioEndpoints(int dataFlow, uint dwStateMask, out IMMDeviceCollection devices);
    void GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint);
    void GetDevice([MarshalAs(UnmanagedType.LPWStr)] string id, out IMMDevice device);
    void RegisterEndpointNotificationCallback(IntPtr client);
    void UnregisterEndpointNotificationCallback(IntPtr client);
  }

  [Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387C5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IMMDeviceCollection {
    void GetCount(out uint count);
    void Item(uint index, out IMMDevice device);
  }

  [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IMMDevice {
    void Activate(ref Guid iid, uint clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object interface_);
    void OpenPropertyStore(int stgmAccess, out IPropertyStore properties);
    void GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
    void GetState(out int state);
  }

  [Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IPropertyStore {
    void GetCount(out uint cProps);
    void GetAt(uint iProp, out PROPERTYKEY pkey);
    void GetValue(ref PROPERTYKEY key, out PROPVARIANT pv);
    void SetValue(ref PROPERTYKEY key, ref PROPVARIANT propvar);
    void Commit();
  }

  [StructLayout(LayoutKind.Sequential)]
  struct PROPERTYKEY { public Guid fmtid; public uint pid; }

  [StructLayout(LayoutKind.Explicit)]
  struct PROPVARIANT {
    [FieldOffset(0)] public ushort vt;
    [FieldOffset(8)] public IntPtr pointerValue;
  }

  [Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IAudioSessionManager2 {
    void GetAudioSessionControl(ref Guid audioSessionGuid, uint streamFlags, out IAudioSessionControl sessionControl);
    void GetSimpleAudioVolume(ref Guid audioSessionGuid, uint streamFlags, out IntPtr audioVolume);
    void GetSessionEnumerator(out IAudioSessionEnumerator sessionEnum);
    void RegisterSessionNotification(IntPtr n);
    void UnregisterSessionNotification(IntPtr n);
    void RegisterDuckNotification([MarshalAs(UnmanagedType.LPWStr)] string sessionId, IntPtr n);
    void UnregisterDuckNotification(IntPtr n);
  }

  [Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IAudioSessionEnumerator {
    void GetCount(out int sessionCount);
    void GetSession(int sessionCount, out IAudioSessionControl session);
  }

  [Guid("F4B1A599-7266-4319-A8BA-D3B391F75B48"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IAudioSessionControl {
    void GetState(out int state);
    void GetDisplayName([MarshalAs(UnmanagedType.LPWStr)] out string displayName);
    void SetDisplayName([MarshalAs(UnmanagedType.LPWStr)] string displayName, ref Guid eventContext);
    void GetIconPath([MarshalAs(UnmanagedType.LPWStr)] out string iconPath);
    void SetIconPath([MarshalAs(UnmanagedType.LPWStr)] string iconPath, ref Guid eventContext);
    void GetGroupingParam(out Guid groupingParam);
    void SetGroupingParam(ref Guid groupingParam, ref Guid eventContext);
    void RegisterAudioSessionNotification(IntPtr n);
    void UnregisterAudioSessionNotification(IntPtr n);
  }

  [Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IAudioSessionControl2 {
    void GetState(out int state);
    void GetDisplayName([MarshalAs(UnmanagedType.LPWStr)] out string displayName);
    void SetDisplayName([MarshalAs(UnmanagedType.LPWStr)] string displayName, ref Guid eventContext);
    void GetIconPath([MarshalAs(UnmanagedType.LPWStr)] out string iconPath);
    void SetIconPath([MarshalAs(UnmanagedType.LPWStr)] string iconPath, ref Guid eventContext);
    void GetGroupingParam(out Guid groupingParam);
    void SetGroupingParam(ref Guid groupingParam, ref Guid eventContext);
    void RegisterAudioSessionNotification(IntPtr n);
    void UnregisterAudioSessionNotification(IntPtr n);
    void GetSessionIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id);
    void GetSessionInstanceIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id);
    void GetProcessId(out int pid);
    int IsSystemSoundsSession();
    void SetDuckingPreference(int optOut);
  }

  [Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IAudioMeterInformation {
    void GetPeakValue(out float peak);
    void GetMeteringChannelCount(out int count);
    void GetChannelsPeakValues(int count, [Out] float[] peaks);
    void QueryHardwareSupport(out int mask);
  }

  [Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface ISimpleAudioVolume {
    void SetMasterVolume(float level, ref Guid eventContext);
    void GetMasterVolume(out float level);
    void SetMute(int mute, ref Guid eventContext);
    void GetMute(out int muted);
  }

  static string DevName(IMMDevice dev) {
    try {
      IPropertyStore ps;
      dev.OpenPropertyStore(0, out ps);
      var key = new PROPERTYKEY { fmtid = new Guid("A45C254E-DF1C-4EFD-8020-67D146A850E0"), pid = 14 };
      PROPVARIANT pv;
      ps.GetValue(ref key, out pv);
      if (pv.vt == 31 && pv.pointerValue != IntPtr.Zero) return Marshal.PtrToStringUni(pv.pointerValue);
    } catch {}
    return "(unknown)";
  }

  public static string Run() {
    var sb = new StringBuilder();
    var en = (IMMDeviceEnumerator)new MMDeviceEnumeratorCom();
    string defRenderId = "", defCaptureId = "";
    try {
      IMMDevice defR;
      en.GetDefaultAudioEndpoint(0, 0, out defR);
      defR.GetId(out defRenderId);
      sb.AppendLine("Default Render (console): " + DevName(defR) + " | " + defRenderId);
    } catch (Exception ex) { sb.AppendLine("Default Render error: " + ex.Message); }
    try {
      IMMDevice defC;
      en.GetDefaultAudioEndpoint(1, 0, out defC);
      defC.GetId(out defCaptureId);
      sb.AppendLine("Default Capture (console): " + DevName(defC) + " | " + defCaptureId);
    } catch (Exception ex) { sb.AppendLine("Default Capture error: " + ex.Message); }

    for (int flow = 0; flow <= 1; flow++) {
      IMMDeviceCollection col = null;
      try { en.EnumAudioEndpoints(flow, 1, out col); }
      catch (Exception ex) { sb.AppendLine("EnumAudioEndpoints flow=" + flow + " error: " + ex.Message); continue; }
      if (col == null) continue;
      uint n;
      col.GetCount(out n);
      sb.AppendLine();
      sb.AppendLine(flow == 0 ? "=== ACTIVE RENDER DEVICES AND SESSIONS ===" : "=== ACTIVE CAPTURE DEVICES ===");
      for (uint i = 0; i < n; i++) {
        IMMDevice dev;
        col.Item(i, out dev);
        string id;
        dev.GetId(out id);
        string name = DevName(dev);
        string flags = "";
        if (id == defRenderId) flags += " [DEFAULT RENDER]";
        if (id == defCaptureId) flags += " [DEFAULT CAPTURE]";
        sb.AppendLine("DEVICE: " + name + flags + " | " + id);
        if (flow != 0) continue;
        try {
          Guid iid = new Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F");
          object o;
          dev.Activate(ref iid, 1, IntPtr.Zero, out o);
          var mgr = (IAudioSessionManager2)o;
          IAudioSessionEnumerator se;
          mgr.GetSessionEnumerator(out se);
          int sc;
          se.GetCount(out sc);
          for (int s = 0; s < sc; s++) {
            IAudioSessionControl ctl;
            se.GetSession(s, out ctl);
            int state;
            ctl.GetState(out state);
            string stateStr = state == 0 ? "Inactive" : (state == 1 ? "Active" : "Expired");
            string dname = "";
            try { ctl.GetDisplayName(out dname); } catch {}
            int pid = -1;
            string ident = "";
            try {
              var ctl2 = (IAudioSessionControl2)ctl;
              ctl2.GetProcessId(out pid);
              ctl2.GetSessionIdentifier(out ident);
            } catch {}
            string proc = "", exe = "", wtitle = "";
            try {
              if (pid > 0) {
                var p = System.Diagnostics.Process.GetProcessById(pid);
                proc = p.ProcessName;
                try { exe = p.MainModule.FileName; } catch { exe = "(access denied)"; }
                try { wtitle = p.MainWindowTitle; } catch {}
              } else { proc = "(system sounds)"; }
            } catch { proc = "(pid " + pid + " gone)"; }
            float peak = -1f, vol = -1f;
            int muted = -1;
            try { var meter = (IAudioMeterInformation)ctl; meter.GetPeakValue(out peak); } catch {}
            try {
              var volIface = (ISimpleAudioVolume)ctl;
              volIface.GetMasterVolume(out vol);
              volIface.GetMute(out muted);
            } catch {}
            sb.AppendLine(string.Format("  sess pid={0} proc={1} state={2} peak={3:F4} vol={4:F2} mute={5} title={6} display={7}", pid, proc, stateStr, peak, vol, muted, wtitle, dname));
            if (!string.IsNullOrEmpty(exe)) sb.AppendLine("       exe=" + exe);
            if (!string.IsNullOrEmpty(ident)) sb.AppendLine("       ident=" + ident);
          }
        } catch (Exception ex) {
          sb.AppendLine("  session enum error: " + ex.GetType().Name + ": " + ex.Message);
        }
      }
    }
    return sb.ToString();
  }
}
'@ -ErrorAction Stop
  1..4 | ForEach-Object {
    $n = $_
    Write-Output ""
    Write-Output "===== SAMPLE $n / 4 ====="
    [AudioProbe]::Run()
    if ($n -lt 4) { Start-Sleep -Milliseconds 600 }
  }
} catch {
  Write-Output "AudioProbe failed: $($_.Exception.Message)"
  if ($_.Exception.InnerException) { Write-Output "Inner: $($_.Exception.InnerException.Message)" }
}

Write-Output ''
Write-Output '=== PROPERTYSTORE KEY COUNT ==='
$store = 'HKCU:\Software\Microsoft\Internet Explorer\LowRegistry\Audio\PolicyConfig\PropertyStore'
if (Test-Path $store) {
  $keys = @(Get-ChildItem $store)
  Write-Output ("PropertyStore subkeys: " + $keys.Count)
  Get-ChildItem $store | ForEach-Object {
    $key = $_
    foreach ($vn in $key.GetValueNames()) {
      $val = $key.GetValue($vn)
      if ($val -is [byte[]]) {
        $text = [System.Text.Encoding]::Unicode.GetString($val) -replace '[^\x20-\x7E\\/:_\-\.\{\}]', ' '
        $text = ($text -replace '\s+', ' ').Trim()
        if ($text.Length -gt 8) { Write-Output ("  " + $key.PSChildName + " / $vn : " + $text.Substring(0, [Math]::Min(400, $text.Length))) }
      } elseif ($val) {
        Write-Output ("  " + $key.PSChildName + " / $vn = " + $val)
      }
    }
  }
} else {
  Write-Output 'PropertyStore key not present.'
}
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
