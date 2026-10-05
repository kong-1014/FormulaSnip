<#
.SYNOPSIS
    以“只复制、不删除源目录”的方式，将 FormulaSnip 迁移到 D 盘。

.DESCRIPTION
    本脚本拒绝覆盖已有目标目录，不使用 /MIR，也不会删除任何源文件。
    成功复制后仍需在 D 盘项目中完成验证；旧目录只能由新的 Codex 会话清理。
#>
[CmdletBinding()]
param(
    [string]$SourcePath = "C:\Users\kongs\Desktop\Formula2latex",
    [string]$TargetPath = "D:\Projects\FormulaSnip"
)

$ErrorActionPreference = "Stop"

function Get-DirectorySize {
    param([Parameter(Mandatory)][string]$Path)

    return (Get-ChildItem -LiteralPath $Path -Recurse -File -Force -ErrorAction Stop |
        Measure-Object -Property Length -Sum).Sum
}

try {
    $SourcePath = [System.IO.Path]::GetFullPath($SourcePath)
    $TargetPath = [System.IO.Path]::GetFullPath($TargetPath)
    $sourceRoot = Get-Item -LiteralPath $SourcePath -ErrorAction Stop

    if (-not $sourceRoot.PSIsContainer) {
        throw "源路径不是目录：$SourcePath"
    }
    if (Test-Path -LiteralPath $TargetPath) {
        throw "目标目录已存在，为避免覆盖其中内容，迁移已停止：$TargetPath"
    }

    $targetDriveName = ([System.IO.Path]::GetPathRoot($TargetPath)).TrimEnd([char]':', [char]'\')
    $targetDrive = Get-PSDrive -Name $targetDriveName -ErrorAction Stop
    if ($targetDrive.Provider.Name -ne "FileSystem") {
        throw "目标盘不是可写文件系统：$targetDriveName"
    }

    # 这些目录均可由依赖安装或打包流程重建；.runtime 例外，因为其中保存发布构建所需模型。
    $excludedDirectoryNames = @(
        ".venv", "venv", ".venv_partial_311", ".python311",
        "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
        "build", ".build_runtime", "tools"
    )
    $excludedDirectories = $excludedDirectoryNames | ForEach-Object { Join-Path $SourcePath $_ }
    $excludedDirectories += @(
        (Join-Path $SourcePath ".runtime\cache"),
        (Join-Path $SourcePath ".runtime\appdata-smoke")
    )
    $excludedFilePatterns = @("*.log", "*.tmp", "*.dmp", "*.stackdump", "*.pyc", "*.pyo")

    $reparsePoints = Get-ChildItem -LiteralPath $SourcePath -Force -Recurse -Attributes ReparsePoint -ErrorAction Stop
    if ($reparsePoints) {
        $paths = ($reparsePoints | Select-Object -ExpandProperty FullName) -join [Environment]::NewLine
        throw "检测到目录联接或符号链接。为避免复制循环，迁移已停止：$([Environment]::NewLine)$paths"
    }

    # 统计迁移候选大小；不计算排除目录和临时文件。
    $candidateFiles = Get-ChildItem -LiteralPath $SourcePath -Recurse -File -Force -ErrorAction Stop | Where-Object {
        $fullName = $_.FullName
        $insideExcludedDirectory = $false
        foreach ($excludedDirectory in $excludedDirectories) {
            if ($fullName.StartsWith($excludedDirectory + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) {
                $insideExcludedDirectory = $true
                break
            }
        }
        $notTemporaryFile = -not ($excludedFilePatterns | Where-Object { $_ -and $fullName -like $_ })
        return (-not $insideExcludedDirectory) -and $notTemporaryFile
    }
    $estimatedBytes = ($candidateFiles | Measure-Object -Property Length -Sum).Sum
    $requiredBytes = $estimatedBytes + 512MB
    if ($targetDrive.Free -lt $requiredBytes) {
        throw "D 盘可用空间不足。预计需要至少 $([math]::Round($requiredBytes / 1GB, 2)) GiB，当前可用 $([math]::Round($targetDrive.Free / 1GB, 2)) GiB。"
    }

    $migrationDirectory = Join-Path $SourcePath "migration"
    New-Item -ItemType Directory -Path $migrationDirectory -Force | Out-Null
    $logPath = Join-Path $migrationDirectory "migration.log"

    Write-Host "将复制：$SourcePath"
    Write-Host "目标位置：$TargetPath"
    Write-Host "预计复制：$([math]::Round($estimatedBytes / 1GB, 2)) GiB"
    Write-Host "排除目录：$($excludedDirectoryNames -join ', ')；.runtime\\cache；.runtime\\appdata-smoke"
    Write-Host "排除文件：$($excludedFilePatterns -join ', ')"
    Write-Host "日志位置：$logPath"

    # 先创建空目标目录；Robocopy 不使用 /MIR，不会删除目标中的额外文件。
    New-Item -ItemType Directory -Path $TargetPath -ErrorAction Stop | Out-Null

    $robocopyArgs = @(
        $SourcePath, $TargetPath,
        "/E", "/COPY:DAT", "/DCOPY:DAT", "/FFT", "/Z", "/R:1", "/W:2", "/XJ",
        "/LOG+:$logPath", "/TEE", "/NP", "/NDL",
        "/XD"
    ) + $excludedDirectories + @("/XF") + $excludedFilePatterns

    & robocopy @robocopyArgs
    $robocopyExitCode = $LASTEXITCODE
    if ($robocopyExitCode -ge 8) {
        throw "Robocopy 复制失败，返回码：$robocopyExitCode。请查看日志：$logPath"
    }
    if ($robocopyExitCode -ge 4) {
        Write-Warning "Robocopy 完成但有警告，返回码：$robocopyExitCode。请查看：$logPath"
    }
    else {
        Write-Host "Robocopy 复制成功，返回码：$robocopyExitCode"
    }
    Write-Host "复制完成。源目录未被删除；请在 D 盘项目完成验证后再决定清理旧目录。"
}
catch {
    Write-Error "迁移已停止：$($_.Exception.Message)"
    exit 1
}

