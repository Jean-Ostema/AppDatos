; Instalador de DataLab (Inno Setup 6). Instala para el usuario actual: no pide permisos de administrador
; y no necesita Python (viene incluido). Compilar:  iscc DataLab.iss  (después de preparar.ps1)
#define AppName "DataLab"
#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif

[Setup]
AppId={{8F6E2B4C-5D1A-4C7B-9E3F-DA7A1AB2026C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=DataLab
DefaultDirName={localappdata}\Programs\DataLab
DefaultGroupName=DataLab
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=DataLab_Instalador
SetupIconFile=..\static\marca\DataLab.ico
UninstallDisplayIcon={app}\DataLab.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\DataLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DataLab"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataLab.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\DataLab.ico"
Name: "{group}\Desinstalar DataLab"; Filename: "{uninstallexe}"
Name: "{userdesktop}\DataLab"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataLab.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\DataLab.ico"; Tasks: escritorio

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataLab.vbs"""; Description: "Abrir DataLab ahora"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app\__pycache__"
Type: filesandordirs; Name: "{app}\app\modulos\__pycache__"
