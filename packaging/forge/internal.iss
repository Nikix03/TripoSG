#ifndef Payload
  #error Define Payload as the absolute path to the reviewed Windows x64 onedir build.
#endif
#ifndef ProductVersion
  #error Define ProductVersion explicitly.
#endif

[Setup]
AppId=AETHRYXStudio.Internal
AppName=AETHRYX Studio (Internal)
AppVersion={#ProductVersion}
DefaultDirName={localappdata}\Programs\AETHRYX Studio Internal
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableDirPage=no
DisableProgramGroupPage=no
DefaultGroupName=AETHRYX Studio (Internal)
DirExistsWarning=auto
AllowNoIcons=yes
Uninstallable=yes
OutputBaseFilename=AETHRYX-Studio-Internal-{#ProductVersion}-x64
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#Payload}\AETHRYXStudio.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Payload}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef HubPayload
Source: "{#HubPayload}\AETHRYXHub.exe"; DestDir: "{app}\Hub"; Flags: ignoreversion
Source: "{#HubPayload}\_internal\*"; DestDir: "{app}\Hub\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
#endif

[Icons]
#ifdef HubPayload
Name: "{group}\AETHRYX Hub"; Filename: "{app}\Hub\AETHRYXHub.exe"
#endif
Name: "{group}\AETHRYX Studio (Internal)"; Filename: "{app}\AETHRYXStudio.exe"
Name: "{group}\Desinstalar AETHRYX Studio (Internal)"; Filename: "{uninstallexe}"
Name: "{userprograms}\AETHRYX Studio (Internal)"; Filename: "{app}\AETHRYXStudio.exe"
Name: "{userdesktop}\AETHRYX Studio (Internal)"; Filename: "{app}\AETHRYXStudio.exe"; Tasks: desktopicon

[Run]
#ifdef HubPayload
Filename: "{app}\Hub\AETHRYXHub.exe"; Parameters: "--smoke-test"; Flags: runhidden skipifnotsilent
#endif
Filename: "{app}\AETHRYXStudio.exe"; Description: "Abrir AETHRYX Studio"; Flags: nowait postinstall skipifsilent unchecked
Filename: "{app}\AETHRYXStudio.exe"; Parameters: "--open-diagnostics"; Description: "Ejecutar diagnóstico inicial del entorno"; Flags: nowait postinstall skipifsilent unchecked
Filename: "{app}\AETHRYXStudio.exe"; Parameters: "--smoke-test"; Flags: runhidden skipifnotsilent; StatusMsg: "Verificando arranque independiente..."
