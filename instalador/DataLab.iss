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
AppPublisherURL=https://jean-ostema.github.io/AppDatos/
AppSupportURL=https://jean-ostema.github.io/AppDatos/
AppUpdatesURL=https://github.com/jean-ostema/appdatos/releases/latest
VersionInfoVersion={#AppVersion}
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
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[CustomMessages]
es.Escritorio=Crear un acceso directo en el escritorio
en.Escritorio=Create a desktop shortcut
pt.Escritorio=Criar um atalho na área de trabalho
es.Accesos=Accesos directos:
en.Accesos=Shortcuts:
pt.Accesos=Atalhos:
es.Abrir=Abrir DataLab ahora
en.Abrir=Open DataLab now
pt.Abrir=Abrir o DataLab agora
es.Desinstalar=Desinstalar DataLab
en.Desinstalar=Uninstall DataLab
pt.Desinstalar=Desinstalar o DataLab

[Tasks]
Name: "escritorio"; Description: "{cm:Escritorio}"; GroupDescription: "{cm:Accesos}"

[Files]
Source: "..\dist\DataLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DataLab"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataLab.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\DataLab.ico"
Name: "{group}\{cm:Desinstalar}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\DataLab"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataLab.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\DataLab.ico"; Tasks: escritorio

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataLab.vbs"""; Description: "{cm:Abrir}"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app\__pycache__"
Type: filesandordirs; Name: "{app}\app\modulos\__pycache__"
