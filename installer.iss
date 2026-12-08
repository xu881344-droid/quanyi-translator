; QuanYi (SpringLingo) Windows installer.
; Build with:
;   "C:\Users\<you>\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer.iss

[Setup]
AppId={{A3D8B6E1-9F2C-4C7A-9E61-3B2D5C8F7A10}
AppName=QuanYi (SpringLingo)
AppVersion=1.1.1
AppVerName=QuanYi (SpringLingo) 1.1.1
AppPublisher=Tovan
AppPublisherURL=https://github.com/xu881344-droid/quanyi-translator
AppSupportURL=https://github.com/xu881344-droid/quanyi-translator/issues
AppUpdatesURL=https://github.com/xu881344-droid/quanyi-translator/releases
DefaultDirName={localappdata}\Programs\QuanYi
DefaultGroupName=QuanYi
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=release
OutputBaseFilename=QuanYi-Setup-1.1.1
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\QuanYi.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
RestartApplications=no
VersionInfoVersion=1.1.1.0
VersionInfoProductName=QuanYi
VersionInfoCompany=Tovan
VersionInfoDescription=QuanYi (SpringLingo) screenshot translator
UsePreviousAppDir=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "startup"; Description: "Start QuanYi with Windows"; Flags: unchecked

[Files]
Source: "dist\QuanYi\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\QuanYi (SpringLingo)"; Filename: "{app}\QuanYi.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\QuanYi (SpringLingo)"; Filename: "{app}\QuanYi.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "QuanYi"; ValueData: """{app}\QuanYi.exe"" --autostart"; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\QuanYi.exe"; Description: "Launch QuanYi"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
