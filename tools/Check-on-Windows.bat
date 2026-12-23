@echo off
rem Check-on-Windows.bat - runs PDFSearch's own tests on this computer and prints a few facts to
rem paste to Claude, whose sessions work in a clone of the repository and cannot run Windows.
rem The tests use synthetic PDFs in a temporary folder: the real index and the collection are never read.
title PDFSearch: check on Windows
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo The .venv folder is missing - run PDFSearch-SETUP.bat first.
    pause
    exit /b 1
)
echo PDFSearch check on %COMPUTERNAME%
".venv\Scripts\python.exe" -B -c "import sys, platform; sys.path.insert(0, 'app'); from version import __version__ as v; print('Version: ' + v); print('Python:  ' + platform.python_version())"
for /f "delims=" %%i in ('git rev-parse --short HEAD 2^>nul') do echo Commit:  %%i
for /f %%n in ('git status --porcelain --untracked-files^=no 2^>nul ^| find /c /v ""') do echo Tracked files changed here and not committed: %%n
echo.
".venv\Scripts\python.exe" -B tools\test_pdfsearch.py
".venv\Scripts\python.exe" -B tests\test_app.py
echo.
echo Select the lines above, copy them, and paste them to Claude.
pause
