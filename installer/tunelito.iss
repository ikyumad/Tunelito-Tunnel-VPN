#define MyAppName "Tunelito"
#define MyAppVersion "1.0.10"
#define MyAppPublisher "Tunelito"
#define MyAppExeName "Tunelito.exe"

[Setup]
AppId={{a1f9898b-ba1c-42fa-a385-7fcc579472a7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppComments=Proton VPN somente nos aplicativos marcados.
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=..\dist
OutputBaseFilename=Tunelito-Setup-{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=..\LICENSE
VersionInfoVersion=1.0.10.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion=1.0.10.0

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Tunelito\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\instalar_atalhos.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\THIRD-PARTY-NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\abrir_vpn.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; IconIndex: 0; Comment: "Tunelito - Proton VPN so nos aplicativos marcados"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\abrir_vpn.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; IconIndex: 0; Tasks: desktopicon

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\instalar_atalhos.ps1"""; Flags: runhidden waituntilterminated; StatusMsg: "Criando a tarefa agendada do Tunelito..."
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /TN ""{#MyAppName}"" /F"; Flags: runhidden; RunOnceId: "RemoveTask"

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\Tunelito"
Type: filesandordirs; Name: "{app}\logs"

[Code]
function TunelitoRodando(): Boolean;
begin
  Result := CheckForMutexes('TunelitoSingleInstance,Local\TunelitoSingleInstance');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
  I: Integer;
  FlagPath: String;
begin
  Result := '';
  // Instalacao por cima da versao antiga: pede para o Tunelito em execucao
  // fechar sozinho (pelo arquivo quit.flag, que faz ele desligar o tunel e
  // sair), espera ate 15 s e, se ainda estiver aberto, encerra a forca.
  if TunelitoRodando() then
  begin
    FlagPath := ExpandConstant('{localappdata}\Tunelito\runtime\quit.flag');
    SaveStringToFile(FlagPath, 'quit', False);
    for I := 1 to 30 do
    begin
      Sleep(500);
      if not TunelitoRodando() then
        Break;
    end;
    if TunelitoRodando() then
    begin
      Exec('taskkill.exe', '/F /IM Tunelito.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Sleep(1000);
    end;
  end;
  // Garante que o tunel (sing-box) nao esteja em uso na pasta de instalacao.
  Exec('taskkill.exe', '/F /IM tunelito-tunnel.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  DeleteFile(ExpandConstant('{localappdata}\Tunelito\runtime\quit.flag'));
end;
