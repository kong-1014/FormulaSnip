; FormulaSnip 正式安装包（Inno Setup 6）
; 发布新版本时只需修改 AppVersion，切勿修改 AppId。

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

#define AppName "FormulaSnip"
#define AppPublisher "FormulaSnip"
#define AppExeName "FormulaSnip.exe"
#define AppIdValue "{{7E1EE89E-2955-4EC2-84C3-E5E41ED3038C}"

[Setup]
AppId={#AppIdValue}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableWelcomePage=no
DisableDirPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename={#AppName}-Setup-{#AppVersion}
SetupIconFile=..\assets\FormulaSnip.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
ShowLanguageDialog=auto
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} 安装程序
VersionInfoProductName={#AppName}
VersionInfoProductVersion={#AppVersion}

; 正式代码签名预留：
; 获得可信代码签名证书后，可在本机 Inno Setup 配置 SignTool，
; 再启用 SignTool=... 与 SignedUninstaller=yes。不要提交证书或密码。
; SignTool=FormulaSnipSignTool
; SignedUninstaller=yes

[Languages]
Name: "chinesesimp"; MessagesFile: "languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加快捷方式："; Flags: unchecked

[InstallDelete]
; 升级前只清理随程序发布的第三方运行源码，避免旧版本缓存文件残留。
; 用户历史、设置和模型缓存位于 %LOCALAPPDATA%\FormulaSnip，不在此范围内。
Type: filesandordirs; Name: "{app}\_internal\runtime_sources"

[Files]
; PyInstaller 当前使用 onedir，必须递归包含整个 dist\FormulaSnip。
Source: "..\dist\FormulaSnip\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "运行 {#AppName}"; Flags: nowait postinstall skipifsilent

