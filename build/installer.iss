; Inno Setup 6 — gera build\instalador\Setup_ComissionamentoLT_<versao>.exe
; Compilar:  "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" build\installer.iss

#define AppNome "Comissionamento LT Simplificado"
#define AppVersao "0.7.0"
#define AppExe "ComissionamentoLT.exe"

#define AppAutor "Tiago Carvalho Gomes"
#define AppURL "https://github.com/tiagoc135/ComissionamentoLT"

[Setup]
AppId={{6E3C0B52-8A0F-4C51-9A57-2B7C2B1C6F41}
AppName={#AppNome}
AppVersion={#AppVersao}
AppVerName={#AppNome} {#AppVersao}
AppPublisher={#AppAutor}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
AppCopyright=Copyright (c) 2026 {#AppAutor} - Licença MIT
LicenseFile=..\LICENSE
VersionInfoProductName={#AppNome}
VersionInfoVersion={#AppVersao}
DefaultDirName={autopf}\{#AppNome}
DefaultGroupName={#AppNome}
DisableProgramGroupPage=yes
; Permite instalar sem administrador (só para o usuário) ou para todos
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=instalador
OutputBaseFilename=Setup_ComissionamentoLT_{#AppVersao}
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"
Name: "notificacoes"; Description: "Avisar prazos de pendências mesmo com o programa fechado (inicia com o Windows)"; GroupDescription: "Notificações:"

[Files]
Source: "dist\ComissionamentoLT\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LEIA-ME_INSTALACAO.txt"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\AVISOS_DE_TERCEIROS.md"; DestDir: "{app}"; DestName: "AVISOS_DE_TERCEIROS.txt"; Flags: ignoreversion
Source: "..\POLITICA_DE_PRIVACIDADE.md"; DestDir: "{app}"; DestName: "POLITICA_DE_PRIVACIDADE.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppNome}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Leia-me de instalação e solução de problemas"; Filename: "{app}\LEIA-ME_INSTALACAO.txt"
Name: "{autodesktop}\{#AppNome}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ComissionamentoLT_Notificacoes"; ValueData: """{app}\{#AppExe}"" --agente"; Tasks: notificacoes; Flags: uninsdeletevalue

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "EncerrarAgente"

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "--agente"; Flags: nowait runasoriginaluser; Tasks: notificacoes
Filename: "{app}\{#AppExe}"; Description: "Abrir o {#AppNome}"; Flags: nowait postinstall skipifsilent

; Observação: o desinstalador NÃO apaga o diretório de dados escolhido pelo usuário.
