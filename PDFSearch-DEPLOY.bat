@echo off
rem PDFSearch-DEPLOY.bat - copy PDFSearch and the PDF collection to the UniMelb research VM and
rem (re)start it there (runs tools\deploy.ps1). Needs the University VPN. See server\README-SERVER.md.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\deploy.ps1"
if errorlevel 1 (
    echo.
    echo deploy.ps1 reported an error - see above.
)
pause
