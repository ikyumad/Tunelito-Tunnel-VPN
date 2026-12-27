param([string]$Action = "status")

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class ProtonNative {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
}
"@

function Get-ProtonWindow {
  $root = [System.Windows.Automation.AutomationElement]::RootElement
  $cond = [System.Windows.Automation.Condition]::TrueCondition
  $wins = $root.FindAll([System.Windows.Automation.TreeScope]::Children, $cond)
  foreach ($w in $wins) {
    if ($w.Current.Name -eq "Proton VPN" -and $w.Current.ClassName -eq "WinUIDesktopWin32WindowClass") { return $w }
  }
  return $null
}

function Get-Buttons($win) {
  $cond = [System.Windows.Automation.Condition]::TrueCondition
  $all = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
  $out = @()
  foreach ($e in $all) {
    if ($e.Current.ControlType -eq [System.Windows.Automation.ControlType]::Button) {
      $name = $e.Current.Name
      if (-not $name) {
        $kids = $e.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
        foreach ($k in $kids) { if ($k.Current.Name) { $name = $k.Current.Name; break } }
      }
      $out += [pscustomobject]@{ Element = $e; Name = $name }
    }
  }
  return $out
}

function Get-State($win) {
  $btns = Get-Buttons $win
  $names = @($btns | ForEach-Object { $_.Name })
  $connected = $false
  foreach ($n in $names) { if ($n -match "^(Desconectar|Disconnect)$") { $connected = $true } }
  $ip = ""
  $cond = [System.Windows.Automation.Condition]::TrueCondition
  $texts = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
  foreach ($t in $texts) {
    if ($t.Current.ControlType -eq [System.Windows.Automation.ControlType]::Text -and $t.Current.Name -match "^\d{1,3}(\.\d{1,3}){3}$") { $ip = $t.Current.Name; break }
  }
  return [pscustomobject]@{ running = $true; connected = $connected; ip = $ip }
}

$win = Get-ProtonWindow
if (-not $win) {
  if ($Action -eq "status") { Write-Output (@{ running = $false; connected = $false; ip = "" } | ConvertTo-Json -Compress) }
  else { Write-Output (@{ ok = $false; error = "Proton VPN nao esta aberto" } | ConvertTo-Json -Compress) }
  exit 0
}

if ($Action -eq "status") {
  $st = Get-State $win
  Write-Output ($st | ConvertTo-Json -Compress)
  exit 0
}

$targetNames = @()
if ($Action -eq "disconnect") { $targetNames = @("Desconectar", "Disconnect") }
elseif ($Action -eq "connect") { $targetNames = @("Conectar", "Connect") }
else { Write-Output (@{ ok = $false; error = "acao invalida" } | ConvertTo-Json -Compress); exit 1 }

$btns = Get-Buttons $win
$btn = $null
foreach ($b in $btns) { if ($targetNames -contains $b.Name) { $btn = $b; break } }
if (-not $btn) {
  $st = Get-State $win
  Write-Output (@{ ok = $true; changed = $false; state = $st } | ConvertTo-Json -Compress)
  exit 0
}

$invoked = $false
try {
  $inv = $btn.Element.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
  $inv.Invoke()
  $invoked = $true
} catch {
  $invoked = $false
}
if (-not $invoked) {
  $h = [IntPtr]$win.Current.NativeWindowHandle
  [ProtonNative]::ShowWindow($h, 9) | Out-Null
  [ProtonNative]::BringWindowToTop($h) | Out-Null
  [ProtonNative]::SetForegroundWindow($h) | Out-Null
  Start-Sleep -Milliseconds 500
  $r = $btn.Element.Current.BoundingRectangle
  $x = [int]($r.X + $r.Width / 2); $y = [int]($r.Y + $r.Height / 2)
  [ProtonNative]::SetCursorPos($x, $y) | Out-Null
  Start-Sleep -Milliseconds 250
  [ProtonNative]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 90
  [ProtonNative]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
}

$deadline = (Get-Date).AddSeconds(25)
$changed = $false
while ((Get-Date) -lt $deadline) {
  Start-Sleep -Milliseconds 700
  $st = Get-State $win
  if ($Action -eq "disconnect" -and -not $st.connected) { $changed = $true; break }
  if ($Action -eq "connect" -and $st.connected) { $changed = $true; break }
}
$st = Get-State $win
Write-Output (@{ ok = $true; changed = $changed; state = $st } | ConvertTo-Json -Compress)
