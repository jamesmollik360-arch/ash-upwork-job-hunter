; Inno Setup Script for Nova Upwork Hunter
; Produces installer\output\NovaUpworkHunter_Setup_v<VERSION>.exe
; Compatible with AppUpdateHelper silent upgrades:
;   /SP- /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /RESTARTAPPLICATIONS

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

#define MyAppName "Nova Upwork Hunter"
#define MyAppPublisher "Nova Upwork Hunter"
#define MyAppExeName "NovaUpworkHunter.exe"
#define MyAppURL "https://github.com/jamesmollik360-arch/nova-upwork-hunter"

[Setup]
; Fixed GUID ensures future installer updates overwrite cleanly in-place with zero duplicate Windows entries.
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

; Support both per-user (non-admin) and per-machine (Program Files) installation via standard dialog
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

OutputDir=output
OutputBaseFilename=NovaUpworkHunter_Setup_v{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=auto

; Clean silent upgrades via AppUpdateHelper (closes & restarts app smoothly)
CloseApplications=yes
CloseApplicationsFilter={#MyAppExeName}
RestartApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "installnodejs"; Description: "Install Node.js LTS via winget (required for 1-Click Upwork Sign-In)"; GroupDescription: "Dependencies (Node.js not detected):"; Check: IsNodeJsMissing

[Files]
; PyInstaller --onedir bundle + version.json for AppUpdateHelper path-scan fallback
; Note: %APPDATA%\NovaUpworkHunter\ is NEVER touched on install, upgrade, or uninstall.
Source: "..\dist\NovaUpworkHunter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\version.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "winget.exe"; Parameters: "install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements --silent"; StatusMsg: "Installing Node.js LTS (required for 1-Click Upwork MCP Sign-In)..."; Flags: runhidden waituntilterminated skipifsilent; Tasks: installnodejs; Check: IsNodeJsMissing
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
function IsNodeJsMissing: Boolean;
var
  ResultCode: Integer;
begin
  // Check standard Windows install folders first
  if FileExists(ExpandConstant('{commonpf}\nodejs\npx.cmd')) or
     FileExists(ExpandConstant('{commonpf32}\nodejs\npx.cmd')) or
     FileExists(ExpandConstant('{localappdata}\Programs\nodejs\npx.cmd')) then
  begin
    Result := False;
    Exit;
  end;

  // Fallback: check PATH via where.exe
  if Exec(ExpandConstant('{sys}\where.exe'), 'npx.cmd', '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    Result := (ResultCode <> 0);
  end
  else
  begin
    Result := True;
  end;
end;
