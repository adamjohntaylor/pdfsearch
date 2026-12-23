@echo off
rem PDFSearch-RUN.bat - start PDFSearch.
rem
rem   PDFSearch-RUN.bat            in a window of its own, with no console (since 1.12.0). Close the
rem                                window to stop. Started again while it runs, it brings the window forward.
rem   PDFSearch-RUN.bat console    as before 1.12.0: the purple server window, which shows each file as it
rem                                is indexed, and PDFSearch in the browser. Also the way to see why it does
rem                                not start. Add --min to start that window minimised.
rem
rem A shortcut made before 1.12.0 with --min keeps working: with no console there is nothing to minimise.
cd /d "%~dp0"
set "CONSOLE="
echo %*| findstr /i /c:"console" /c:"--no-wt" >nul && set "CONSOLE=1"

rem --- the environment: made on the first run, with this window open to show it
if exist ".venv\Scripts\python.exe" goto ready
title PDFSearch - first start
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
echo Creating Python environment with "%PY%" ...
"%PY%" -m venv .venv
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r tools\PDFSearch-requirements.txt
if errorlevel 1 (
    echo The packages could not be installed. Check the internet connection, then start PDFSearch again.
    rmdir /s /q .venv
    pause
    exit /b 1
)

:ready
rem The folder's icon in Explorer: desktop.ini is made on each computer, not kept in git (1.12.2).
if not exist desktop.ini if exist "tools\set-folder-icon.bat" call "tools\set-folder-icon.bat" /quiet
if defined CONSOLE goto console
start "" ".venv\Scripts\pythonw.exe" -B app\app.py --window
exit /b 0

:console
rem Open in Windows Terminal when it is installed (its windows make URLs clickable with
rem Ctrl+click; the classic console cannot). WT_SESSION is set once we are inside it.
rem --no-wt   do not hand over to Windows Terminal (used internally)
set "WT="
if exist "%LocalAppData%\Microsoft\WindowsApps\wt.exe" set "WT=%LocalAppData%\Microsoft\WindowsApps\wt.exe"
if not defined WT for /f "delims=" %%W in ('where wt.exe 2^>nul') do if not defined WT set "WT=%%~W"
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
".venv\Scripts\python.exe" app\app.py
pause
