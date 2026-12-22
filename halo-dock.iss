#define AppName "Halo Dock"
#define AppVersion "1.0.1"

[Setup]
AppId={{B1A0EF18-716E-4F40-B082-108B8D7F3E8D}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Simon
DefaultDirName={localappdata}\Programs\Halo Dock
DefaultGroupName=Halo Dock
PrivilegesRequired=lowest
AppMutex=Local\HaloDockDesktopInstance
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#ifdef TestBuild
OutputDir=build\installer-test
OutputBaseFilename=Halo-Dock-Test
Uninstallable=no
#else
OutputDir=installer
OutputBaseFilename=Halo-Dock-Setup-1.0.1
#endif
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=yes
LicenseFile=LICENSE
UninstallDisplayIcon={app}\Halo Dock.exe

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
english.StartWithWindows=Start Halo Dock when I sign in to Windows
french.StartWithWindows=Lancer Halo Dock à la connexion à Windows
english.DesktopIcon=Create a desktop shortcut
french.DesktopIcon=Créer un raccourci sur le bureau
english.LaunchApp=Launch Halo Dock
french.LaunchApp=Lancer Halo Dock

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; Flags: unchecked
Name: "startup"; Description: "{cm:StartWithWindows}"; Flags: unchecked

[Files]
Source: "dist\Halo Dock.exe"; DestDir: "{app}"; Flags: ignoreversion

#ifndef TestBuild
[Icons]
Name: "{group}\Halo Dock"; Filename: "{app}\Halo Dock.exe"
Name: "{autodesktop}\Halo Dock"; Filename: "{app}\Halo Dock.exe"; Tasks: desktopicon
Name: "{userstartup}\Halo Dock"; Filename: "{app}\Halo Dock.exe"; Tasks: startup

[Run]
Filename: "{app}\Halo Dock.exe"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent
#endif

[UninstallDelete]
Type: files; Name: "{app}\language.txt"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  LanguageCode: String;
begin
  if CurStep = ssPostInstall then begin
    if ActiveLanguage = 'english' then LanguageCode := 'en'
    else LanguageCode := 'fr';
    if not SaveStringToFile(ExpandConstant('{app}\language.txt'), LanguageCode, False) then
      RaiseException('Unable to save the selected language.');
  end;
end;
