#ifdef TestBuild
  #define ProductName "H SPACE Installer Test"
  #define InstallId "{{D8C56FA1-97A3-49AB-B84D-DCC11AC93905}"
  #define OutputName "H-SPACE-Setup-Test"
#else
  #define ProductName "H SPACE"
  #define InstallId "{{A672DFEA-28E9-4174-B1AB-F572D5CCED15}"
  #define OutputName "H-SPACE-Setup"
#endif
#define AppVersion "2.0.0"
#define Bundle "..\dist\H SPACE"

[Setup]
AppId={#InstallId}
AppName={#ProductName}
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\{#ProductName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
DisableProgramGroupPage=yes
DisableDirPage=yes
SetupIconFile=..\src\limousine\presentation\web\static\web\hspace-desktop.ico
UninstallDisplayIcon={app}\H SPACE.exe
OutputDir=..\dist
OutputBaseFilename={#OutputName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "{#Bundle}\H SPACE.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Bundle}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#WebViewBootstrapper}"; DestName: "MicrosoftEdgeWebView2Setup.exe"; Flags: dontcopy

[Icons]
Name: "{userdesktop}\{#ProductName}"; Filename: "{app}\H SPACE.exe"; WorkingDir: "{app}"; AppUserModelID: "HSPACE.DesktopPreview"
Name: "{userprograms}\{#ProductName}"; Filename: "{app}\H SPACE.exe"; WorkingDir: "{app}"; AppUserModelID: "HSPACE.DesktopPreview"

[Run]
Filename: "{app}\H SPACE.exe"; Description: "Open H SPACE"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebViewClient = 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function WebViewRegistered(Root: Integer): Boolean;
var
  Version: String;
begin
  Result :=
    RegQueryStringValue(Root, WebViewClient, 'pv', Version) and
    (Trim(Version) <> '') and
    (Trim(Version) <> '0.0.0.0');
end;

function WebViewAvailable(): Boolean;
begin
  Result := WebViewRegistered(HKCU) or WebViewRegistered(HKLM32);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ExitCode: Integer;
begin
  Result := '';
  if WebViewAvailable() then
    Exit;

  ExtractTemporaryFile('MicrosoftEdgeWebView2Setup.exe');
  if Exec(
    ExpandConstant('{tmp}\MicrosoftEdgeWebView2Setup.exe'),
    '/silent /install',
    '',
    SW_HIDE,
    ewWaitUntilTerminated,
    ExitCode
  ) then
    Log('Microsoft WebView2 bootstrapper returned ' + IntToStr(ExitCode));

  if not WebViewAvailable() then
    Result := 'H SPACE requires Microsoft Edge WebView2 Runtime. Connect to the Internet and retry setup.';
end;
