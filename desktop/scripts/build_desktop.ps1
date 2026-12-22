param(
    [string]$Version = "1.0.0",
    [switch]$SkipPyInstaller,
    [switch]$SkipFrontend
)

$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$FrontendDir = Join-Path $Root "frontend"
$BackendDir = Join-Path $Root "backend"
$DesktopDir = Join-Path $Root "desktop"
$StagedDir = Join-Path $DesktopDir "staged"
$DistElectron = Join-Path $DesktopDir "dist-electron"
$ReleaseDir = Join-Path $Root "release-artifacts"

Write-Host "=== StreamCut Studio Windows Desktop Build (v$Version) ===" -ForegroundColor Cyan

# 1. Generate official .ico / .png icon
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    throw "Backend Python venv not found at $PythonExe"
}
& $PythonExe (Join-Path $DesktopDir "scripts\generate_icon.py")
if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }

# 2. Build React Frontend
if (-not $SkipFrontend) {
    Write-Host "[1/6] Building React frontend..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
    } finally {
        Pop-Location
    }
}

# 3. Build PyInstaller Backend
if (-not $SkipPyInstaller) {
    Write-Host "[2/6] Freezing FastAPI backend with PyInstaller..." -ForegroundColor Yellow
    Push-Location $BackendDir
    try {
        & $PythonExe -m PyInstaller --noconfirm --clean streamcut_backend.spec
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }
    } finally {
        Pop-Location
    }
}

# 4. Stage extraResources for Electron
Write-Host "[3/6] Staging backend, frontend, FFmpeg, Node.js, shaders, and licenses..." -ForegroundColor Yellow
if (Test-Path $StagedDir) {
    Remove-Item $StagedDir -Recurse -Force
}
New-Item -ItemType Directory -Path $StagedDir -Force | Out-Null

$StagedBackend = Join-Path $StagedDir "backend"
$StagedFrontend = Join-Path $StagedDir "frontend"
$StagedBin = Join-Path $StagedDir "bin"
$StagedShaders = Join-Path $StagedBin "shaders"
$StagedLicenses = Join-Path $StagedDir "licenses"

Copy-Item (Join-Path $BackendDir "dist\streamcut-backend") $StagedBackend -Recurse -Force
Copy-Item (Join-Path $FrontendDir "dist") $StagedFrontend -Recurse -Force
New-Item -ItemType Directory -Path $StagedShaders -Force | Out-Null
New-Item -ItemType Directory -Path $StagedLicenses -Force | Out-Null

# Copy bundled GLSL shader
$ShaderSrc = Join-Path $BackendDir "bin\shaders\streamcut_enhance.glsl"
if (Test-Path $ShaderSrc) {
    Copy-Item $ShaderSrc $StagedShaders -Force
}

# Locate and bundle ffmpeg.exe + ffprobe.exe + GPL license
$FfmpegCmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $FfmpegCmd) { throw "ffmpeg.exe not found on PATH" }
$FfmpegExe = $FfmpegCmd.Source
$FfmpegBinDir = Split-Path $FfmpegExe -Parent
$FfprobeExe = Join-Path $FfmpegBinDir "ffprobe.exe"
if (-not (Test-Path $FfprobeExe)) {
    $FfprobeCmd = Get-Command ffprobe -ErrorAction SilentlyContinue
    if (-not $FfprobeCmd) { throw "ffprobe.exe not found" }
    $FfprobeExe = $FfprobeCmd.Source
}
Copy-Item $FfmpegExe $StagedBin -Force
Copy-Item $FfprobeExe $StagedBin -Force

$FfmpegRoot = Split-Path $FfmpegBinDir -Parent
foreach ($licFile in @("LICENSE", "README.txt")) {
    $cand = Join-Path $FfmpegRoot $licFile
    if (Test-Path $cand) {
        Copy-Item $cand (Join-Path $StagedLicenses "FFmpeg-$licFile.txt") -Force
    }
}

# Locate and bundle node.exe (MIT) for yt-dlp EJS challenge solver
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $NodeCmd) { throw "node.exe not found on PATH" }
$NodeExe = $NodeCmd.Source
Copy-Item $NodeExe $StagedBin -Force
$NodeRoot = Split-Path $NodeExe -Parent
$NodeLic = Join-Path $NodeRoot "LICENSE"
if (Test-Path $NodeLic) {
    Copy-Item $NodeLic (Join-Path $StagedLicenses "Node-LICENSE.txt") -Force
}

Copy-Item (Join-Path $Root "THIRD_PARTY_NOTICES.md") (Join-Path $StagedLicenses "THIRD_PARTY_NOTICES.md") -Force

# 5. Build Electron NSIS Installer & Unpacked Directory
Write-Host "[4/6] Packaging Windows NSIS installer with electron-builder..." -ForegroundColor Yellow
if (Test-Path $DistElectron) {
    Remove-Item $DistElectron -Recurse -Force
}
Push-Location $DesktopDir
try {
    npx electron-builder --win --x64 --config.extraMetadata.version=$Version
    if ($LASTEXITCODE -ne 0) { throw "electron-builder failed" }
} finally {
    Pop-Location
}

# 6. Prepare Release Artifacts (Setup.exe, Portable.zip, SHA256SUMS.txt)
Write-Host "[5/6] Creating Portable ZIP and SHA256 checksums..." -ForegroundColor Yellow
if (Test-Path $ReleaseDir) {
    Remove-Item $ReleaseDir -Recurse -Force
}
New-Item -ItemType Directory -Path $ReleaseDir -Force | Out-Null

$SetupExe = Get-ChildItem $DistElectron -Filter "StreamCutStudio-v*-Windows-x64-Setup.exe" | Select-Object -First 1
if (-not $SetupExe) { throw "NSIS Setup.exe not found in $DistElectron" }
$TargetSetup = Join-Path $ReleaseDir "StreamCutStudio-v$Version-Windows-x64-Setup.exe"
Copy-Item $SetupExe.FullName $TargetSetup -Force

$WinUnpacked = Join-Path $DistElectron "win-unpacked"
if (-not (Test-Path $WinUnpacked)) { throw "win-unpacked directory not found in $DistElectron" }

$PortableStage = Join-Path $DistElectron "portable-stage"
$PortableRoot = Join-Path $PortableStage "StreamCutStudio-v$Version-Windows-x64-Portable"
New-Item -ItemType Directory -Path $PortableRoot -Force | Out-Null
Copy-Item "$WinUnpacked\*" $PortableRoot -Recurse -Force
Set-Content -Path (Join-Path $PortableRoot "portable.mode") -Value "StreamCut Studio Portable Mode - stores settings and exports in .\StreamCutData" -Encoding UTF8

$TargetPortable = Join-Path $ReleaseDir "StreamCutStudio-v$Version-Windows-x64-Portable.zip"
Compress-Archive -Path $PortableRoot -DestinationPath $TargetPortable -CompressionLevel Optimal -Force

Write-Host "[6/6] Computing SHA256SUMS.txt..." -ForegroundColor Yellow
$Checksums = @()
foreach ($artifact in @($TargetSetup, $TargetPortable)) {
    $hash = (Get-FileHash -Path $artifact -Algorithm SHA256).Hash.ToLower()
    $name = Split-Path $artifact -Leaf
    $Checksums += "$hash  $name"
}
Set-Content -Path (Join-Path $ReleaseDir "SHA256SUMS.txt") -Value $Checksums -Encoding ASCII

Get-ChildItem $ReleaseDir | Select-Object Name, @{Name="SizeMB";Expression={[math]::Round($_.Length / 1MB, 2)}} | Format-Table -AutoSize
Write-Host "Build completed successfully! Artifacts in: $ReleaseDir" -ForegroundColor Green
