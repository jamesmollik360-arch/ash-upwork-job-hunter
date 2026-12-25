; Inno Setup Script for Ash Upwork Job Hunter (By Jamil Mollick)
; Produces installer\output\AshUpworkJobHunter_Setup_v<VERSION>.exe
; Compatible with AppUpdateHelper silent upgrades:
;   /SP- /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /RESTARTAPPLICATIONS

#ifndef MyAppVersion
  #define MyAppVersion "1.10.0"
#endif

#define MyAppName "Ash Upwork Job Hunter"
#define MyAppPublisher "Jamil Mollick"
#define MyAppExeName "AshUpworkJobHunter.exe"
#define MyAppURL "https://github.com/jamesmollik360-arch/ash-upwork-job-hunter"

[Setup]
; Fixed GUID ensures clean in-place upgrades with zero duplicate Windows Installed Apps entries.
AppId={{B4E7F2A9-3C18-4D65-9E41-7A2F8B6C0D19}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes

; Per-user or per-machine install dialog
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

OutputDir=output
OutputBaseFilename=AshUpworkJobHunter_Setup_v{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=auto

; Smooth silent updates via AppUpdateHelper
CloseApplications=yes
CloseApplicationsFilter={#MyAppExeName}
RestartApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "installnodejs"; Description: "Install Node.js LTS via winget (required for 1-Click Upwork Sign-In)"; GroupDescription: "Dependencies (Node.js not detected):"; Check: IsNodeJsMissing

[Files]
; PyInstaller --onedir bundle + version.json (User data in %APPDATA%\AshUpworkJobHunter\ is untouched)
Source: "..\dist\AshUpworkJobHunter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\version.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; AppUserModelID: "AshUpworkJobHunter.Desktop.App.1"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; AppUserModelID: "AshUpworkJobHunter.Desktop.App.1"; Tasks: desktopicon

[Run]
Filename: "winget.exe"; Parameters: "install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements --silent"; StatusMsg: "Installing Node.js LTS (required for 1-Click Upwork MCP Sign-In)..."; Flags: runhidden waituntilterminated skipifsilent; Tasks: installnodejs; Check: IsNodeJsMissing
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
function IsNodeJsMissing: Boolean;
var
  ResultCode: Integer;
begin
  if FileExists(ExpandConstant('{commonpf}\nodejs\npx.cmd')) or
     FileExists(ExpandConstant('{commonpf32}\nodejs\npx.cmd')) or
     FileExists(ExpandConstant('{localappdata}\Programs\nodejs\npx.cmd')) then
  begin
    Result := False;
    Exit;
  end;

  if Exec(ExpandConstant('{sys}\where.exe'), 'npx.cmd', '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    Result := (ResultCode <> 0);
  end
  else
  begin
    Result := True;
  end;
end;
