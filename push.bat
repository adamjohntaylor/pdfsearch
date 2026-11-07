@echo off
rem push.bat - commit and push PDFSearch to GitHub (runs push.ps1 beside it).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0push.ps1"
if errorlevel 1 (
    echo.
    echo push.ps1 reported an error - see above.
    pause
)
