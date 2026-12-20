@echo off
setlocal
set "APP_DIR=%~dp0"
set "VENV_PYTHONW=%APP_DIR%.venv\Scripts\pythonw.exe"

if not exist "%VENV_PYTHONW%" (
    echo VaultPDF virtual environment not found at "%VENV_PYTHONW%".
    pause
    exit /b 1
)

start "" /D "%APP_DIR%" "%VENV_PYTHONW%" -m vaultpdf %*
endlocal
