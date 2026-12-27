Option Explicit
Dim APP_NAME, sh, rc, rcq, fso, base, exePath, shellApp
APP_NAME = "Tunelito"
Set sh = CreateObject("WScript.Shell")
rc = sh.Run("schtasks.exe /run /tn """ & APP_NAME & """", 0, True)
If rc <> 0 Then
  rcq = sh.Run("schtasks.exe /query /tn """ & APP_NAME & """", 0, True)
  If rcq <> 0 Then
    Set fso = CreateObject("Scripting.FileSystemObject")
    base = fso.GetParentFolderName(WScript.ScriptFullName)
    exePath = base & "\Tunelito.exe"
    Set shellApp = CreateObject("Shell.Application")
    shellApp.ShellExecute exePath, "", base, "runas", 1
  End If
End If
