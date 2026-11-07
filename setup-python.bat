@echo off
rem One-off: install Python 3.13 (user scope, added to PATH, with the py launcher) via winget,
rem then start PDFSearch. Safe to re-run; winget reports if it is already installed.
cd /d "%~dp0"
where winget >nul 2>&1 || (echo winget is not available on this PC. Install Python from https://www.python.org/downloads/windows/ ticking "Add python.exe to PATH". & pause & exit /b 1)
echo Installing Python 3.13 ...
winget install --id Python.Python.3.13 -e --accept-source-agreements --accept-package-agreements --override "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0"
echo.
echo Python installed. Starting PDFSearch in a new window (PATH is refreshed there) ...
start "PDFSearch" cmd /c "%~dp0run.bat"
pause
