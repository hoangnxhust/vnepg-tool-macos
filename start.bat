@echo off
REM ══════════════════════════════════════════════════════════════════
REM VNeGP Agent — Windows Start Script
REM ══════════════════════════════════════════════════════════════════

setlocal

set SCRIPT_DIR=%~dp0
set VENV_DIR=%SCRIPT_DIR%.venv
set PORT=1234
set DOWNLOAD_DIR=%USERPROFILE%\Downloads\VNeGP

echo.
echo   VNeGP Agent
echo   ══════════════════════════════════════
echo.

REM Check Python
where python >nul 2>&1
if errorlevel 1 (
    echo   [ERROR] Python is not installed.
    echo   Please install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

REM Create virtual environment if not exists
if not exist "%VENV_DIR%" (
    echo   Creating virtual environment...
    python -m venv "%VENV_DIR%"
)

REM Activate venv
call "%VENV_DIR%\Scripts\activate.bat"

REM Install dependencies
echo   Installing dependencies...
pip install -q -r "%SCRIPT_DIR%requirements.txt"

REM Create download directory
if not exist "%DOWNLOAD_DIR%" mkdir "%DOWNLOAD_DIR%"

echo.
echo   Starting VNeGP Agent...
echo.

python "%SCRIPT_DIR%server.py" --port %PORT% --download-dir "%DOWNLOAD_DIR%"

pause
