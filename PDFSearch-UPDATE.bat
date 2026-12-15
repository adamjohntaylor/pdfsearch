@echo off
rem PDFSearch-UPDATE.bat - fetch and apply the latest PDFSearch commits from GitHub (runs tools\pull.ps1).
rem Run it on every computer after a Claude session has pushed a change (the usual way since 1.11.0),
rem or on a computer you did NOT commit from; PDFSearch-PUSH.bat is the other direction.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\pull.ps1"
if errorlevel 1 (
    echo.
    echo pull.ps1 reported an error - see above.
    pause
)
