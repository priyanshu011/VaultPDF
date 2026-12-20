$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$TargetExe   = Join-Path $ProjectRoot ".venv\Scripts\pythonw.exe"
$IconPath    = Join-Path $ProjectRoot "assets\vaultpdf.ico"
$DesktopDir  = [Environment]::GetFolderPath("Desktop")
$ShortcutLnk = Join-Path $DesktopDir "VaultPDF.lnk"

if (-not (Test-Path $TargetExe)) {
    throw "Virtual environment pythonw.exe not found at $TargetExe"
}

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutLnk)
$Shortcut.TargetPath = $TargetExe
$Shortcut.Arguments = "-m vaultpdf"
$Shortcut.WorkingDirectory = $ProjectRoot
$Shortcut.Description = "VaultPDF — Offline Material 3 PDF Merger"
if (Test-Path $IconPath) {
    $Shortcut.IconLocation = "$IconPath,0"
}
$Shortcut.Save()

Write-Host "Created Desktop shortcut: $ShortcutLnk"
