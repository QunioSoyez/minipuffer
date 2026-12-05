; miniPuffer - Inno Setup script (builds miniPuffer-Setup-<version>.exe)
;
; 1. Build the app first:   ..\..\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean minipuffer.spec
; 2. Then compile this:     "<Inno Setup 6 folder>\ISCC.exe" installer\minipuffer.iss
; Output: installer\Output\miniPuffer-Setup-<version>.exe
;
; Per-user install (no admin prompt) to %LOCALAPPDATA%\Programs\miniPuffer, so the app can keep
; writing settings.json and logs\ next to miniPuffer.exe.
; Upgrades: run a newer Setup over the old one. settings.json, logs\ and a custom
; assets\background.jpg are kept.
;
; Bump AppVersion for every release (match the GitHub release tag, e.g. v1.0.0).

#define AppName "miniPuffer"
#define AppVersion "1.0.0"
#define AppPublisher "Michael Barnes"
#define AppURL "https://github.com/QunioSoyez/minipuffer"
#define AppExe "miniPuffer.exe"

[Setup]
; AppId identifies the app for upgrades/uninstall. Never change it.
AppId={{76E28424-F7C7-4F0F-A46A-69E8A88C4340}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=Output
OutputBaseFilename=miniPuffer-Setup-{#AppVersion}
SetupIconFile=..\assets\minipuffer.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start miniPuffer when I sign in to Windows"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
; Everything PyInstaller built, except the default background (handled below)
Source: "..\dist\miniPuffer\*"; DestDir: "{app}"; Excludes: "assets\background.jpg,logs\*,settings.json"; Flags: ignoreversion recursesubdirs createallsubdirs
; Default background only on first install, so a user's own background.jpg survives upgrades
Source: "..\dist\miniPuffer\assets\background.jpg"; DestDir: "{app}\assets"; Flags: onlyifdoesntexist

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autoprograms}\{#AppName} folder (backgrounds, logs)"; Filename: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: startup

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start miniPuffer now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Stop the tray app before its files are removed
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "StopMiniPuffer"

[UninstallDelete]
; Files the app created itself (not tracked by the installer)
Type: filesandordirs; Name: "{app}\logs"
Type: files; Name: "{app}\settings.json"
