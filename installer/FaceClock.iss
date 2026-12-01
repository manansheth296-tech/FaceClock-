#ifndef AppVersion
  #define AppVersion "0.1.1"
#endif

[Setup]
AppId={{8E3D4B7C-4A2E-4E9B-9E1D-7F6A3C2B1A09}
AppName=FaceClock
AppVersion={#AppVersion}
AppPublisher=manansheth296-tech
DefaultDirName={autopf}\FaceClock
DefaultGroupName=FaceClock
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputDir=..\release
OutputBaseFilename=FaceClock-v{#AppVersion}-win64-Setup
UninstallDisplayIcon={app}\FaceClock.exe

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\FaceClock\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\FaceClock"; Filename: "{app}\FaceClock.exe"
Name: "{group}\Uninstall FaceClock"; Filename: "{uninstallexe}"
Name: "{autodesktop}\FaceClock"; Filename: "{app}\FaceClock.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FaceClock.exe"; Description: "{cm:LaunchProgram,FaceClock}"; Flags: nowait postinstall skipifsilent
