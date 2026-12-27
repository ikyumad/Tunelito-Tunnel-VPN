$ErrorActionPreference = "Stop"
$AppName = "Tunelito"
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $base "Tunelito.exe"
if (-not (Test-Path $exe)) { throw "Tunelito.exe nao encontrado em $base" }
$taskName = $AppName

$action = New-ScheduledTaskAction -Execute $exe -WorkingDirectory $base
$trigger = New-ScheduledTaskTrigger -Once -At ([datetime]"2099-01-01 00:00")
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Abre o $AppName (Proton VPN so nos apps marcados)." -Force | Out-Null
Write-Output "OK: tarefa '$taskName' criada."
