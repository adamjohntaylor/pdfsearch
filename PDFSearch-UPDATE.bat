@echo off
rem PDFSearch-UPDATE.bat - fetch and apply the latest PDFSearch commits from GitHub (runs tools\pull.ps1).
rem Use it on the machine you did NOT commit from; PDFSearch-PUSH.bat is the other direction.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\pull.ps1"
if errorlevel 1 (
    echo.
    echo pull.ps1 reported an error - see above.
    pause
)
