[Setup]
AppId=AniForge
AppName=AniForge
AppVersion={#Version}
AppPublisher=AniForge
AppPublisherURL=https://github.com/byte-banditt/AniForge
VersionInfoVersion={#Version}.0
DefaultDirName={localappdata}\Programs\AniForge
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\AniForge.exe
SetupIconFile={#Build}\AniForge.ico
OutputBaseFilename=AniForge-{#Version}-windows-x64
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "{#Build}\AniForge\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\AniForge"; Filename: "{app}\AniForge.exe"

[Run]
Filename: "{app}\AniForge.exe"; Description: "Start AniForge"; Flags: nowait postinstall skipifsilent
