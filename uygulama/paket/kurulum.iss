; Inno Setup tarifi (Windows). `python -m uygulama.uygulama_derle <sürüm>` çağırır.
; Yönetici izni istemez: uygulama kullanıcı klasörüne kurulur.
[Setup]
AppId={{6E1B0B7C-6D0B-4F0E-9C59-0C0D5C1B7A63}
AppName=Anket Tarama
AppVersion={#Surum}
DefaultDirName={localappdata}\Programs\Anket Tarama
DefaultGroupName=Anket Tarama
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Cikti}
OutputBaseFilename={#DosyaAdi}
SetupIconFile={#Simge}
UninstallDisplayIcon={app}\Anket Tarama.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Kaynak}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Anket Tarama"; Filename: "{app}\Anket Tarama.exe"
Name: "{userdesktop}\Anket Tarama"; Filename: "{app}\Anket Tarama.exe"; Tasks: masaustu

[Run]
Filename: "{app}\Anket Tarama.exe"; Description: "{cm:LaunchProgram,Anket Tarama}"; Flags: nowait postinstall skipifsilent
