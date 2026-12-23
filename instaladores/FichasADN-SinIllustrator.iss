; Instalador de Fichas ADN - Sin Illustrator (PDF)
; Compilar con Inno Setup 6:  ISCC.exe FichasADN-SinIllustrator.iss

#define MyAppName "Fichas ADN - Sin Illustrator (PDF)"
#define MyAppVersion "1.4"
#define MyAppPublisher "Arrendamientos del Norte"
#define MyAppExeName "FichasADN-SinIllustrator.exe"
#define MyAppFolder "FichasADN-SinIllustrator"

[Setup]
AppId={{A7F3E2B4-5C1D-4E8A-9B6F-1C2D3E4F5A61}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=(c) 2026 Arrendamientos del Norte
DefaultDirName={autopf}\FichasADN\{#MyAppFolder}
DefaultGroupName=Fichas ADN
DisableProgramGroupPage=yes
DisableStartupPrompt=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\distribucion
OutputBaseFilename=Instalador-FichasADN-SinIllustrator-PDF-v1.4
SetupIconFile=..\app-sin-illustrator\logo-arr-del-norte-removebg-preview.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
InfoBeforeFile=..\empaquetado\ANTES-SinIllustrator.txt
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
MinVersion=10.0
VersionInfoVersion=1.4.0.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\app-sin-illustrator\FichasADN-SinIllustrator\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\empaquetado\LEEME-SinIllustrator.txt"; DestDir: "{app}"; DestName: "LEEME.txt"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Fichas ADN\Fichas ADN - Sin Illustrator (PDF)"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\Fichas ADN - Sin Illustrator (PDF)"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent
