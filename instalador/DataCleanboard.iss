; Instalador de DataCleanboard (Inno Setup 6). Instala para el usuario actual: no pide permisos de administrador
; y no necesita Python (viene incluido). Compilar:  iscc DataCleanboard.iss  (después de preparar.ps1)
#define AppName "DataCleanboard"
#ifndef AppVersion
  #define AppVersion "2.2.0"
#endif

[Setup]
AppId={{8F6E2B4C-5D1A-4C7B-9E3F-DA7A1AB2026C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=DataCleanboard
AppPublisherURL=https://jean-ostema.github.io/AppDatos/
AppSupportURL=https://jean-ostema.github.io/AppDatos/
AppUpdatesURL=https://github.com/jean-ostema/appdatos/releases/latest
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\DataCleanboard
DefaultGroupName=DataCleanboard
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=DataCleanboard_Instalador
; Antes se llamaba DataLab. El AppId NO se cambia: así Windows actualiza la instalación anterior en su misma carpeta
; (los datos y la licencia están aparte, en %USERPROFILE%\.datalab y %APPDATA%\DataLab) en vez de instalar otra copia.
UsePreviousGroup=no
SetupIconFile=..\static\marca\DataLab.ico
UninstallDisplayIcon={app}\DataCleanboard.ico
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
es.Abrir=Abrir DataCleanboard ahora
en.Abrir=Open DataCleanboard now
pt.Abrir=Abrir o DataCleanboard agora
es.Desinstalar=Desinstalar DataCleanboard
en.Desinstalar=Uninstall DataCleanboard
pt.Desinstalar=Desinstalar o DataCleanboard

[Tasks]
Name: "escritorio"; Description: "{cm:Escritorio}"; GroupDescription: "{cm:Accesos}"

[InstallDelete]
; Accesos directos con el nombre anterior (se reemplazan por los nuevos)
Type: files; Name: "{userprograms}\DataLab\*DataLab.lnk"
Type: dirifempty; Name: "{userprograms}\DataLab"
Type: files; Name: "{userdesktop}\DataLab.lnk"; Tasks: escritorio

[Files]
Source: "..\dist\DataCleanboard\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DataCleanboard"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataCleanboard.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\DataCleanboard.ico"
Name: "{group}\{cm:Desinstalar}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\DataCleanboard"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataCleanboard.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\DataCleanboard.ico"; Tasks: escritorio

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\DataCleanboard.vbs"""; Description: "{cm:Abrir}"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app\__pycache__"
Type: filesandordirs; Name: "{app}\app\modulos\__pycache__"
