[CmdletBinding()]
param(
    [ValidatePattern('^\d+\.\d+\.\d+$')]
    [string]$Version = "1.0.0",
    [string]$IsccPath
)

$ErrorActionPreference = "Stop"
$ProjectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$DistDir = Join-Path $ProjectRoot "dist\FormulaSnip"
$MainExe = Join-Path $DistDir "FormulaSnip.exe"
$InternalDir = Join-Path $DistDir "_internal"
$IssFile = Join-Path $PSScriptRoot "FormulaSnip.iss"
$ReleaseDir = [System.IO.Path]::GetFullPath((Join-Path $ProjectRoot "release"))
$ExpectedInstaller = Join-Path $ReleaseDir "FormulaSnip-Setup-$Version.exe"

function Find-Iscc {
    param([string]$ExplicitPath)

    if ($ExplicitPath) {
        $resolved = [System.IO.Path]::GetFullPath($ExplicitPath)
        if (Test-Path -LiteralPath $resolved -PathType Leaf) {
            return $resolved
        }
        throw "找不到指定的 Inno Setup 编译器：$resolved"
    }

    $pathCommand = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
    if ($pathCommand) {
        return $pathCommand.Source
    }

    $candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )

    $registryKeys = @(
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1"
    )
    foreach ($key in $registryKeys) {
        if (Test-Path $key) {
            $installLocation = (Get-ItemProperty $key -ErrorAction SilentlyContinue).InstallLocation
            if ($installLocation) {
                $candidates += Join-Path $installLocation "ISCC.exe"
            }
        }
    }

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            return [System.IO.Path]::GetFullPath($candidate)
        }
    }

    throw (
        "未找到 Inno Setup 6 的 ISCC.exe。`n" +
        "请先从 https://jrsoftware.org/isdl.php 安装 Inno Setup 6，`n" +
        "然后重新运行本脚本；也可以使用 -IsccPath 指定 ISCC.exe。"
    )
}

if (-not (Test-Path -LiteralPath $IssFile -PathType Leaf)) {
    throw "缺少安装脚本：$IssFile"
}
if (-not (Test-Path -LiteralPath $MainExe -PathType Leaf)) {
    throw "缺少 PyInstaller 成品：$MainExe`n请先运行 scripts\build_exe.ps1。"
}
if (-not (Test-Path -LiteralPath $InternalDir -PathType Container)) {
    throw "dist 输出不完整：缺少 $InternalDir。FormulaSnip 是 onedir 应用，不能只保留 EXE。"
}

$RequiredModelFiles = @(
    "config.json",
    "encoder_model.onnx",
    "decoder_model.onnx"
)
$ModelDir = Join-Path $InternalDir "models\mfr-1.5-onnx"
foreach ($file in $RequiredModelFiles) {
    $path = Join-Path $ModelDir $file
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "dist 输出缺少内置识别模型：$path"
    }
}

$Compiler = Find-Iscc -ExplicitPath $IsccPath
New-Item -ItemType Directory -Path $ReleaseDir -Force | Out-Null

# 只清理本项目 release 目录内同名安装包，并验证目标没有逃逸出项目目录。
$releasePrefix = $ReleaseDir.TrimEnd('\') + '\'
if (-not $ExpectedInstaller.StartsWith($releasePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "拒绝清理意外路径：$ExpectedInstaller"
}
Get-ChildItem -LiteralPath $ReleaseDir -Filter "FormulaSnip-Setup-*.exe" -File |
    ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force }

$DistFiles = Get-ChildItem -LiteralPath $DistDir -Recurse -File
$DistBytes = ($DistFiles | Measure-Object -Property Length -Sum).Sum
Write-Host "已检查 onedir：$($DistFiles.Count) 个文件，$([Math]::Round($DistBytes / 1MB, 2)) MB"
Write-Host "Inno Setup：$Compiler"
Write-Host "正在编译安装包，请耐心等待……"

& $Compiler "/DAppVersion=$Version" $IssFile
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup 编译失败，退出代码：$LASTEXITCODE"
}
if (-not (Test-Path -LiteralPath $ExpectedInstaller -PathType Leaf)) {
    throw "编译器未生成预期文件：$ExpectedInstaller"
}

$Installer = Get-Item -LiteralPath $ExpectedInstaller
$Hash = Get-FileHash -LiteralPath $ExpectedInstaller -Algorithm SHA256
Write-Host ""
Write-Host "安装包构建完成"
Write-Host "路径：$($Installer.FullName)"
Write-Host "大小：$([Math]::Round($Installer.Length / 1MB, 2)) MB ($($Installer.Length) bytes)"
Write-Host "SHA-256：$($Hash.Hash)"

