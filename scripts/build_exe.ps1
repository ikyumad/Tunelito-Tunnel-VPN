# Gera dist\Tunelito\ (Tunelito.exe + bin\tunelito-tunnel.exe + docs).
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root
python scripts/build.py
if ($LASTEXITCODE -ne 0) { throw "Falha no build do executavel (codigo $LASTEXITCODE)" }
Write-Output "OK: dist\Tunelito pronto."
