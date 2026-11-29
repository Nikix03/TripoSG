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
DisableProgramGroupPage=yes
OutputBaseFilename=AETHRYX-Studio-Internal-{#ProductVersion}-x64
CloseApplications=yes

[Files]
Source: "{#Payload}\AETHRYXStudio.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Payload}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\AETHRYX Studio (Internal)"; Filename: "{app}\AETHRYXStudio.exe"
