@echo off
rem PDFSearch-PULL.bat - fetch and apply the latest PDFSearch commits from GitHub (runs tools\pull.ps1).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\pull.ps1"
if errorlevel 1 (
    echo.
    echo pull.ps1 reported an error - see above.
    pause
)
