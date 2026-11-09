@echo off
rem Open in Windows Terminal when it is installed (its windows make URLs clickable with
rem Ctrl+click; the classic console cannot). WT_SESSION is set once we are inside it.
set "WT="
if exist "%LocalAppData%\Microsoft\WindowsApps\wt.exe" set "WT=%LocalAppData%\Microsoft\WindowsApps\wt.exe"
if not defined WT for /f "delims=" %%W in ('where wt.exe 2^>nul') do if not defined WT set "WT=%%~W"
rem Arguments: --min     start the server window minimised (put it in the desktop
rem                       shortcut with tools\install-desktop-shortcut.bat /min; the
rem                       shortcut's own "Run: Minimized" does not reach Windows Terminal)
rem            --no-wt   do not hand over to Windows Terminal (used internally)
set "MIN="
echo %*| findstr /c:"--min" >nul && set "MIN=1"
set "NOWT="
echo %*| findstr /c:"--no-wt" >nul && set "NOWT=1"
if not defined WT_SESSION if not defined NOWT if defined WT (
    start "" "%WT%" -w new --size 100,37 --title "PDF SEARCH SERVER" cmd /c ""%~f0" --no-wt %*"
    exit /b 0
)
title PDF SEARCH SERVER
rem Windows Terminal ignores "start /min" and a shortcut's "Run: Minimized", so the window
rem is minimised by title from a script, in the background, once the title above is set.
if defined MIN start "" /b powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\minimise-window.ps1" -Force >nul 2>&1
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
    echo Python 3 was not found. Run PDFSearch-SETUP.bat first.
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
