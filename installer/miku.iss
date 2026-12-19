; Project Miku: the offline Windows installer (Inno Setup 6.3 or newer). See installer\README.md.
;   1. python installer\pack.py                       fills D:\miku-installer\stage
;   2. put a portable Python 3.12 in D:\miku-installer\tools\python, and vc_redist.x64.exe beside it
;   3. ISCC.exe installer\miku.iss                    writes D:\miku-installer\out\ProjectMiku-Setup*.*
#ifndef Work
  #define Work "D:\miku-installer"
#endif

[Setup]
AppId={{6C1E8B0A-4C1D-4B57-9D0E-2B8A7F1C9E31}
AppName=Project Miku
AppVersion=3.0
AppPublisher=TechMindMerge
AppPublisherURL=https://github.com/sylesh2011/ProjectMiku
; per user: she writes her memory and logs into her own folder
PrivilegesRequired=lowest
DefaultDirName={localappdata}\ProjectMiku
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile={#Work}\stage\LICENSE
; far past what one .exe can hold: setup.exe plus data files that stay beside it
DiskSpanning=yes
DiskSliceSize=2000000000
Compression=lzma2/fast
SolidCompression=no
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=8
OutputDir={#Work}\out
OutputBaseFilename=ProjectMiku-Setup
UninstallDisplayName=Project Miku

[Files]
Source: "{#Work}\stage\*"; DestDir: "{app}"; Excludes: "\.miku-stage"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Work}\tools\python\*"; DestDir: "{app}\python"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Work}\tools\vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Tasks]
Name: desktopicon; Description: "Put a shortcut on the desktop"

[Icons]
Name: "{autoprograms}\Project Miku\Start Project Miku"; Filename: "{app}\Start_ProjectMiku.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\Project Miku\Stop Project Miku"; Filename: "{app}\Stop_ProjectMiku.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\Project Miku\Set API key"; Filename: "{app}\python\python.exe"; Parameters: "-X utf8 installer\finish.py key"; WorkingDir: "{app}"
Name: "{autodesktop}\Project Miku"; Filename: "{app}\Start_ProjectMiku.bat"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Start_ProjectMiku.bat"; Description: "Start her now"; WorkingDir: "{app}"; Flags: postinstall skipifsilent shellexec nowait

[InstallDelete]
; the paper doll earlier versions installed: the puppy in ui/helper.js took its place
Type: filesandordirs; Name: "{app}\avatar\models\Host"

[UninstallDelete]
; the key does not stay behind; her memories do (delete the folder to remove them too)
Type: files; Name: "{app}\brain\.env"
Type: files; Name: "{app}\config\openai_compat.json"
; nor their Zepto login
Type: filesandordirs; Name: "{app}\brain\zepto_profile"
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\.cache"

[Code]
var
  KeyPage: TInputQueryWizardPage;

procedure InitializeWizard;
begin
  KeyPage := CreateInputQueryPage(wpSelectDir, 'Your NVIDIA API key',
    'She thinks with a model on NVIDIA''s servers, so she needs your own key and an internet connection.',
    'Get a free key at build.nvidia.com and paste it here. It stays on this computer. To change it later, use ' +
    'the "Set API key" shortcut in the Start menu.');
  KeyPage.Add('API key:', True);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Key: String;
  I: Integer;
begin
  Result := True;
  if CurPageID <> KeyPage.ID then
    Exit;
  Key := Trim(KeyPage.Values[0]);
  { without a key the page she opens would ask for another provider's: only a silent install may leave it out }
  if (Key = '') and not WizardSilent then
  begin
    MsgBox('Paste your NVIDIA API key to continue (free at build.nvidia.com).', mbError, MB_OK);
    Result := False;
    Exit;
  end;
  for I := 1 to Length(Key) do
    if (Ord(Key[I]) < 33) or (Ord(Key[I]) > 126) or (Pos(Key[I], '"#$''\`') > 0) then
    begin
      MsgBox('That does not look like a key: it has a space or a quote in it.', mbError, MB_OK);
      Result := False;
      Exit;
    end;
end;

{ the Microsoft runtime her voice and hearing need: only asked for (with its permission prompt) when missing or old }
function RuntimeMissing: Boolean;
var
  Installed, Minor: Cardinal;
  Where: String;
begin
  Where := 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64';
  Result := not (RegQueryDWordValue(HKLM64, Where, 'Installed', Installed) and (Installed = 1)
    and RegQueryDWordValue(HKLM64, Where, 'Minor', Minor) and (Minor >= 44));
end;

function InitializeSetup: Boolean;
begin
  Result := True;
  if not FileExists(ExpandConstant('{sys}\nvidia-smi.exe')) then
    Result := SuppressibleMsgBox('No NVIDIA graphics driver was found. She needs an NVIDIA card with about 8 GB of ' +
      'memory and its driver. Install anyway?', mbConfirmation, MB_YESNO, IDYES) = IDYES;
end;

procedure WriteKey(Key: String);
var
  Lines: TArrayOfString;
  I: Integer;
  Path: String;
begin
  Path := ExpandConstant('{app}\brain\.env');
  if not LoadStringsFromFile(Path, Lines) then
    Exit;
  for I := 0 to GetArrayLength(Lines) - 1 do
    if Pos('NVIDIA_API_KEY=', Lines[I]) = 1 then
      Lines[I] := 'NVIDIA_API_KEY=' + Key;
  SaveStringsToUTF8FileWithoutBOM(Path, Lines, False);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if CurStep <> ssPostInstall then
    Exit;
  if Trim(KeyPage.Values[0]) <> '' then
    WriteKey(Trim(KeyPage.Values[0]));
  WizardForm.StatusLabel.Caption := 'Setting her up...';
  if RuntimeMissing then
    ShellExec('', ExpandConstant('{tmp}\vc_redist.x64.exe'), '/install /quiet /norestart', '', SW_SHOW,
      ewWaitUntilTerminated, Code);
  if (not Exec(ExpandConstant('{app}\python\python.exe'), '-X utf8 installer\finish.py setup',
      ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, Code)) or (Code <> 0) then
    SuppressibleMsgBox('Setting her up did not finish. Open a command window in ' + ExpandConstant('{app}') +
      ' and run: python\python.exe installer\finish.py setup', mbError, MB_OK, IDOK);
end;
