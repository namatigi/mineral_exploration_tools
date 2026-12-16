; Inno Setup script for zamex Desktop (Windows x64).
; Built by .github/workflows/windows-installer.yml on a Windows runner:
;   ISCC.exe /DAppVersion=0.2.0 packaging\windows\zamex.iss
; Input: the PyInstaller onedir build in packaging\dist\zamex-desktop\
; Output: packaging\dist\zamex-Desktop-<version>-Windows-x64-setup.exe
;
; Installs per user by default (no administrator rights needed, which matters on
; company laptops); an administrator can still choose "install for all users".

#ifndef AppVersion
  #define AppVersion "0.2.0"
#endif
#define AppName "zamex Desktop"
#define AppExe "zamex-desktop.exe"

[Setup]
; Keep this AppId fixed across versions so upgrades replace the old install.
AppId={{7D3B6E1A-5C2F-4B8E-9A41-2E6F0C9D8B37}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=zamex
AppComments=Mineral exploration toolkit for Zambia: prospectivity, drone surveys, soil sampling, geochemistry
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SourceDir=..\dist
OutputDir=.
OutputBaseFilename=zamex-Desktop-{#AppVersion}-Windows-x64-setup
SetupIconFile=..\icon\zamex.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
LZMANumBlockThreads=4
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "zamex-desktop\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Files the app may create next to itself. User projects live in Documents and are never touched.
Type: filesandordirs; Name: "{app}\__pycache__"
