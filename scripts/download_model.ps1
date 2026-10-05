param(
    [string]$Destination = ".runtime\models\pix2text\1.1\mfr-1.5-onnx"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
$ModelDir = [System.IO.Path]::GetFullPath((Join-Path $ProjectRoot $Destination))
$Workspace = [System.IO.Path]::GetFullPath($ProjectRoot)

if (-not $ModelDir.StartsWith($Workspace + [System.IO.Path]::DirectorySeparatorChar)) {
    throw "Destination must stay inside the project workspace: $ModelDir"
}

New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null

$BaseUrl = "https://hf-mirror.com/breezedeus/pix2text-mfr-1.5/resolve/main"
$SmallFiles = @(
    "config.json",
    "generation_config.json",
    "preprocessor_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json"
)
$LargeFiles = @(
    "decoder_model.onnx",
    "encoder_model.onnx"
)

foreach ($Name in $SmallFiles) {
    $Output = Join-Path $ModelDir $Name
    & curl.exe -L --fail --retry 5 --connect-timeout 30 --output $Output "$BaseUrl/$Name`?download=true"
    if ($LASTEXITCODE -ne 0) {
        throw "Download failed: $Name"
    }
}

foreach ($Name in $LargeFiles) {
    $Output = Join-Path $ModelDir $Name
    & curl.exe -L --fail --retry 5 --connect-timeout 30 -C - --output $Output "$BaseUrl/$Name`?download=true"
    if ($LASTEXITCODE -ne 0) {
        throw "Download failed: $Name"
    }
}

$ExpectedHashes = @{
    "decoder_model.onnx" = "917deb98e91a0453c5f234f58a0f32f9fb037de8527c7eb4ed394daf9e692f2a"
    "encoder_model.onnx" = "080a3f660f08bc9ebcacdd96e34be6b6400f8c7e62d7cd0dd8251badc37f610b"
}

foreach ($Name in $ExpectedHashes.Keys) {
    $Actual = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $ModelDir $Name)).Hash.ToLowerInvariant()
    if ($Actual -ne $ExpectedHashes[$Name]) {
        throw "SHA256 mismatch: $Name"
    }
}

$Files = Get-ChildItem -LiteralPath $ModelDir -File
$Total = ($Files | Measure-Object -Property Length -Sum).Sum
Write-Host "Model download verified: $($Files.Count) files, $([math]::Round($Total / 1MB, 2)) MB"

