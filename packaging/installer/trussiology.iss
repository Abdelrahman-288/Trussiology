; Optional single-file installer. build.ps1 compiles it when Inno Setup 6 is installed.
; Same result as Install.cmd: per-user, no administrator rights, .truss file type.
#define Version GetEnv("TRUSSIOLOGY_VERSION")

[Setup]
AppName=Trussiology
AppVersion={#Version}
AppPublisher=Trussiology
DefaultDirName={localappdata}\Programs\Trussiology
DefaultGroupName=Trussiology
PrivilegesRequired=lowest
ChangesAssociations=yes
OutputDir=..\..\dist
OutputBaseFilename=Trussiology-setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\Trussiology.exe

[Files]
Source: "..\..\dist\Trussiology\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\Trussiology"; Filename: "{app}\Trussiology.exe"

[Registry]
Root: HKCU; Subkey: "Software\Classes\.truss"; ValueType: string; ValueData: "Trussiology.Project"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\Trussiology.Project"; ValueType: string; ValueData: "Trussiology project"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Trussiology.Project\DefaultIcon"; ValueType: string; ValueData: """{app}\Trussiology.exe"",0"
Root: HKCU; Subkey: "Software\Classes\Trussiology.Project\shell\open\command"; ValueType: string; ValueData: """{app}\Trussiology.exe"" ""%1"""

[Run]
Filename: "{app}\Trussiology.exe"; Description: "Start Trussiology"; Flags: postinstall nowait skipifsilent
