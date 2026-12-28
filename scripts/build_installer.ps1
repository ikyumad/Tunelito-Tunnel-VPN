# Gera dist\Tunelito-Setup-1.0.10.exe (Inno Setup 6) e o zip dist\Tunelito-1.0.10-win64.zip.
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root
python scripts/build.py --installer
if ($LASTEXITCODE -ne 0) { throw "Falha no build do instalador (codigo $LASTEXITCODE)" }
python -c "import zipfile, pathlib; d=pathlib.Path('dist'); z=d/'Tunelito-1.0.10-win64.zip'; zf=zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=9); zf.write(d/'Tunelito-Setup-1.0.10.exe','Tunelito-Setup-1.0.10.exe'); [zf.write(n,n) for n in ('README.md','LICENSE','THIRD-PARTY-NOTICES.md')]; zf.close(); print('zip:', z)"
if ($LASTEXITCODE -ne 0) { throw "Falha ao gerar o zip (codigo $LASTEXITCODE)" }
Write-Output "OK: dist\Tunelito-Setup-1.0.10.exe e dist\Tunelito-1.0.10-win64.zip prontos."
