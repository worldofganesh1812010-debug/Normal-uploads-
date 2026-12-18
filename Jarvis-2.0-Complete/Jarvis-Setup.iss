; JARVIS 2.0 - Inno Setup 6 script
#define AppName "JARVIS"
#define AppVersion "2.0.0"
#define AppExe "JARVIS.exe"

[Setup]
AppId={{9BF007FC-7AFA-40A2-A702-092B13CBEC87}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Ganesh K
DefaultDirName={autopf}\JARVIS
DefaultGroupName=JARVIS
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName=JARVIS 2.0
OutputDir=release
OutputBaseFilename=Jarvis-Setup
SetupIconFile=assets\jarvis_icon.ico
WizardImageFile=assets\wizard_large.bmp
WizardSmallImageFile=assets\wizard_small.bmp
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "Start JARVIS when Windows starts"; GroupDescription: "Startup:"

[Files]
Source: "dist\JARVIS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\JARVIS"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\{#AppExe}"
Name: "{group}\Uninstall JARVIS"; Filename: "{uninstallexe}"
Name: "{autodesktop}\JARVIS"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JARVIS"; ValueData: """{app}\{#AppExe}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch JARVIS now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "taskkill.exe"; Parameters: "/f /im {#AppExe}"; Flags: runhidden; RunOnceId: "KillJarvis"

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\JARVIS"
