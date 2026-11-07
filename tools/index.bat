@echo off
rem PDFSearch - (re)index the folders listed in config\config.json from the command line.
rem   index.bat            incremental update
rem   index.bat --rebuild  start from scratch
rem   index.bat --ocr      OCR pages that have no text layer (needs Tesseract)
cd /d "%~dp0.."
rem --- locate a Python 3 interpreter without relying on PATH ---
set "PY="
for %%P in ("%LocalAppData%\Programs\Python\Python313\python.exe" "%LocalAppData%\Programs\Python\Python312\python.exe" "%LocalAppData%\Programs\Python\Python311\python.exe" "%ProgramFiles%\Python313\python.exe" "%ProgramFiles%\Python312\python.exe") do (
    if not defined PY if exist "%%~P" set "PY=%%~P"
)
if not defined PY for /f "delims=" %%P in ('where python 2^>nul') do if not defined PY if /i not "%%~dpP"=="%LocalAppData%\Microsoft\WindowsApps\" set "PY=%%~P"
if not defined PY (
    echo Python 3 was not found. Run PDFSearch-setup.bat first.
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating Python environment with "%PY%" ...
    "%PY%" -m venv .venv
    ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
    ".venv\Scripts\python.exe" -m pip install --quiet -r tools\PDFSearch-requirements.txt
)
".venv\Scripts\python.exe" app\indexer.py %*
pause
