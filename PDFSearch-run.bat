@echo off
title PDF SEARCH SERVER
color 5F
rem Window about 800x600 pixels at the default console font (100 columns x 37 lines),
rem with a 3000-line scroll-back so indexing output is not lost.
powershell -NoProfile -Command "$h=(Get-Host).UI.RawUI; $b=$h.BufferSize; $b.Width=100; $b.Height=3000; $h.BufferSize=$b; $w=$h.WindowSize; $w.Width=100; $w.Height=37; $h.WindowSize=$w" >nul 2>&1
rem PDFSearch - start the search server and open it in your browser.
cd /d "%~dp0"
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
".venv\Scripts\python.exe" app\app.py
pause
