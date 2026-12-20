$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$IconPath  = Join-Path $ProjectRoot "assets\vaultpdf.ico"

if (-not (Test-Path $PythonExe)) {
    throw "Virtual environment python.exe not found at $PythonExe"
}

& $PythonExe -m pip install --upgrade pyinstaller

if (-not (Test-Path $IconPath)) {
    & $PythonExe (Join-Path $ProjectRoot "scripts\generate_icon.py")
}

& $PythonExe -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name "VaultPDF" `
    --icon "$IconPath" `
    --paths (Join-Path $ProjectRoot "src") `
    --add-data "$IconPath;assets" `
    (Join-Path $ProjectRoot "src\vaultpdf\__main__.py")

Write-Host "Standalone build complete: $(Join-Path $ProjectRoot 'dist\VaultPDF\VaultPDF.exe')"
