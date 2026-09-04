; Script do Inno Setup para gerar um instalador de verdade da Astra K-Line
; Diagnostics (Menu Iniciar, atalho opcional na Area de Trabalho,
; desinstalador). Requer que dist\AstraKLineDiagnostics.exe ja tenha sido
; gerado antes (rode build_exe.ps1 primeiro).
;
; Uso: veja build_installer.ps1

#define MyAppName "Astra K-Line Diagnostics"
#define MyAppVersion "1.0.0"
#define MyAppExeName "AstraKLineDiagnostics.exe"

[Setup]
AppId={{B6C2B6C1-6E7D-4B7B-9B7B-ASTRAKLINEDX}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
; Instalacao por usuario (sem UAC) -- evita depender de elevacao admin, que
; nao pode ser concedida interativamente ao reinstalar via script/CI.
DefaultDirName={localappdata}\Programs\{#MyAppName}
PrivilegesRequired=lowest
DefaultGroupName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=dist
OutputBaseFilename=AstraKLineDiagnostics-Setup
SetupIconFile=gui\assets\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar um atalho na Area de Trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: unchecked

[Files]
Source: "dist\AstraKLineDiagnostics.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName} agora"; Flags: nowait postinstall skipifsilent
