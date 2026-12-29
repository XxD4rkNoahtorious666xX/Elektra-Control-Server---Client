#define MyAppName "Elektra Control Server - Client"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Elektra"

[Setup]
AppId=Elektra.ControlServer.Client
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Elektra\Control Server - Client
DefaultGroupName={#MyAppName}
OutputDir=Output
OutputBaseFilename=Elektra_Control_Server_Client_Setup
SetupIconFile=ELC_client.ico
UninstallDisplayIcon={app}\ELC_client.ico
VersionInfoVersion=1.0.0.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Elektra Control Server - Client Installer
VersionInfoProductName={#MyAppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
CloseApplications=yes

[Languages]
Name: "norwegian"; MessagesFile: "compiler:Languages\Norwegian.isl"

[Tasks]
Name: "desktopicon"; Description: "Opprett snarvei på skrivebordet"

[Files]
Source: "dist\Elektra Control Server - Client.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "ELC_client.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "palett.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\Elektra Control Server - Client"; Filename: "{app}\Elektra Control Server - Client.exe"; WorkingDir: "{app}"; IconFilename: "{app}\ELC_client.ico"
Name: "{autodesktop}\Elektra Control Server - Client"; Filename: "{app}\Elektra Control Server - Client.exe"; WorkingDir: "{app}"; IconFilename: "{app}\ELC_client.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\Elektra Control Server - Client.exe"; Description: "Start Elektra Control Server - Client"; Flags: nowait postinstall skipifsilent unchecked

[UninstallDelete]
Type: files; Name: "{app}\.ecc-firewall-managed"

[Code]
{ Opprett regler med separat UAC. Behold per-user installasjon. }

function ClientExePath: String;
begin
  Result := ExpandConstant('{app}\Elektra Control Server - Client.exe');
end;

{ Encode path as char codes: no user-controlled path is parsed as PowerShell code. }
function PSPathExpression(const Value: String): String;
var
  I: Integer;
begin
  Result := '(-join ([char[]]@(';
  for I := 1 to Length(Value) do
  begin
    if I > 1 then
      Result := Result + ',';
    Result := Result + IntToStr(Ord(Value[I]));
  end;
  Result := Result + ')))';
end;

function FirewallCommand(const InstallRules: Boolean): String;
var
  Prefix: String;
begin
  Prefix := 'Elektra.ECC.Installer.' +
    GetSHA256OfUnicodeString(Lowercase(ClientExePath));
  Result :=
    '$ErrorActionPreference=''Stop''; try {' +
    'Import-Module ($PSHOME+''\Modules\NetSecurity\NetSecurity.psd1''); ' +
    '$p=' + PSPathExpression(ClientExePath) + '; ' +
    '$prefix=''' + Prefix + '''; ' +
    '$names=@(($prefix+''.TCP15002''), ($prefix+''.UDP25001'')); ' +
    '$existing=@(Get-NetFirewallRule -PolicyStore PersistentStore | ' +
    'Where-Object { $names -contains $_.Name }); ' +
    'foreach ($rule in $existing) { Remove-NetFirewallRule -InputObject $rule }; ';

  if InstallRules then
    Result := Result +
      '$common=@{Direction=''Inbound''; Action=''Allow''; Profile=''Private'';' +
      'RemoteAddress=''LocalSubnet''; Program=$p; Enabled=''True'';' +
      'PolicyStore=''PersistentStore''; Group=''Elektra ECS Client Installer''}; ' +
      'New-NetFirewallRule @common -Name $names[0] -DisplayName ''Elektra ECS Client - E-Link TCP 15002'' -Protocol TCP -LocalPort 15002 | Out-Null; ' +
      'New-NetFirewallRule @common -Name $names[1] -DisplayName ''Elektra ECS Client - E-Link UDP 25001'' -Protocol UDP -LocalPort 25001 | Out-Null; ';

  Result := Result + 'exit 0 } catch { Write-Error $_ -ErrorAction Continue; exit 1 }';
end;

function ConfigureFirewall(const InstallRules: Boolean): Boolean;
var
  PSExe, Params: String;
  ResultCode: Integer;
begin
  if IsWin64 then
    PSExe := ExpandConstant('{sysnative}\WindowsPowerShell\v1.0\powershell.exe')
  else
    PSExe := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');

  Params := '-NoLogo -NoProfile -NonInteractive -WindowStyle Hidden -Command "' +
    FirewallCommand(InstallRules) + '"';

  Result := False;
  if not ShellExec('runas', PSExe, Params, ExpandConstant('{win}'),
    SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    Log('ECC firewall: elevation/launch failed: ' + IntToStr(ResultCode));
    Exit;
  end;

  Result := ResultCode = 0;
  Log('ECC firewall: exit code ' + IntToStr(ResultCode));
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if FileExists(ClientExePath) then
    begin
      { Also remember the client install if its EXE is deleted manually later. }
      if not SaveStringToFile(ExpandConstant('{app}\.ecc-firewall-managed'), '1', False) then
        Log('ECC firewall: could not write cleanup marker');
      if not ConfigureFirewall(True) then
        SuppressibleMsgBox(
          'Elektra Control Server - Client ble installert, men brannmurreglene kunne ikke opprettes.' + #13#10 +
          'Godkjenn administratorforespørselen ved ny installasjon, eller opprett reglene manuelt.',
          mbInformation, MB_OK, IDOK);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    if FileExists(ExpandConstant('{app}\.ecc-firewall-managed')) or
       FileExists(ClientExePath) then
    begin
      if not ConfigureFirewall(False) then
        SuppressibleMsgBox(
          'Brannmurreglene kunne ikke fjernes automatisk. Avinstalleringen fortsetter.' + #13#10 +
          'Fjern eventuelt reglene for denne installasjonen manuelt i Windows-brannmuren.',
          mbInformation, MB_OK, IDOK);
    end;
  end;
end;
