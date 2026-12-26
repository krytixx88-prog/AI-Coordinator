; Installateur Inno Setup : par utilisateur, sans droits d'administrateur.
; La version vient de construire.ps1.
#ifndef Version
  #error Lancer packaging\construire.ps1
#endif
[Setup]
AppId={{6B0E7C1D-6E0B-4D0C-9C55-7B1C5C1E2A41}
AppName=AI Coordinator
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\AI Coordinator
DefaultGroupName=AI Coordinator
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Le programme ouvert possède ce verrou : la mise à jour demande de le fermer d'abord.
AppMutex=AI-Coordinator-Ouvert
; Windows garde l'image d'un raccourci par chemin : il lui est demandé de la relire à la fin.
ChangesAssociations=yes
OutputDir=..\dist
OutputBaseFilename=AI-Coordinator-{#Version}-Installation
UninstallDisplayIcon={app}\AI Coordinator.exe
SetupIconFile=..\src\ai_coordinator_gui\assets\logo.ico
WizardStyle=modern
WizardImageFile=logo\installateur-grand-100.bmp,logo\installateur-grand-150.bmp,logo\installateur-grand-200.bmp
WizardSmallImageFile=logo\installateur-petit-100.bmp,logo\installateur-petit-150.bmp,logo\installateur-petit-200.bmp
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Créer un raccourci sur le Bureau"

; Les fichiers de l'ancienne version sont retirés ; les données sont dans un autre dossier.
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\AI Coordinator\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\AI Coordinator"; Filename: "{app}\AI Coordinator.exe"
Name: "{userdesktop}\AI Coordinator"; Filename: "{app}\AI Coordinator.exe"; Tasks: bureau

[Run]
Filename: "{app}\AI Coordinator.exe"; Description: "Ouvrir AI Coordinator"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if (Step = usPostUninstall) and not UninstallSilent then
    MsgBox('Vos projets, missions et éléments en quarantaine sont conservés dans ' +
           ExpandConstant('{localappdata}\AI-Coordinator-GUI') + '.', mbInformation, MB_OK);
end;
