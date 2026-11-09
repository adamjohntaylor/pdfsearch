@echo off
setlocal EnableDelayedExpansion
title PDFSearch setup
color 5F
cd /d "%~dp0"

echo.
echo  ===========================================================
echo   PDFSearch - setup on this computer
echo  ===========================================================
echo.
echo  This will:
echo    1. install Python 3.13 if it is not already here (via winget)
echo    2. build the program's private Python environment
echo    3. ask which folder holds the PDFs to index
echo    4. offer to install Tesseract OCR for scanned PDFs
echo    5. offer to install Windows Terminal (makes the server's address clickable)
echo    6. put a PDFSearch shortcut on the desktop
echo    7. register automatic index updates (every 2 hours, and at logon)
echo    8. start PDFSearch
echo.
echo  No administrator rights are needed, so this also works on a university-managed
echo  computer (Python and Tesseract install per-user; the index update jobs run as you).
echo.

rem ---- guard: do not wipe an existing installation without consent ----------
if exist "index\index.db" (
    echo  An index already exists in this folder, so PDFSearch has been set up here before.
    echo  Continuing will DELETE that index and the Python environment and start again.
    echo.
    choice /c YN /n /m "  Continue and start again? [Y/N] "
    if errorlevel 2 (echo  Setup cancelled. & pause & exit /b 0)
    del /q index\index.db index\index.db-wal index\index.db-shm auto-index.log 2>nul
)
if exist ".venv" (
    echo  Removing the Python environment copied from the other computer ...
    rmdir /s /q ".venv"
)
if exist "app\__pycache__" rmdir /s /q "app\__pycache__"

rem ---- 1. Python ---------------------------------------------------------------
call :findpython
if not defined PY (
    echo.
    echo  Python was not found. Installing Python 3.13 with winget ...
    where winget >nul 2>&1 || (
        echo  winget is not available on this PC. Install Python from
        echo  https://www.python.org/downloads/windows/  ticking "Add python.exe to PATH",
        echo  then run PDFSearch-SETUP.bat again.
        pause & exit /b 1
    )
    winget install --id Python.Python.3.13 -e --accept-source-agreements --accept-package-agreements --override "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0"
    call :findpython
    if not defined PY (echo  Python still not found after installation. Run PDFSearch-SETUP.bat again. & pause & exit /b 1)
)
echo  Using Python: !PY!

rem ---- 2. environment ----------------------------------------------------------
echo.
echo  Building the Python environment (a minute or two) ...
"!PY!" -m venv .venv || (echo  Could not create the environment. & pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r tools\PDFSearch-requirements.txt || (echo  Package installation failed. Check the internet connection and run PDFSearch-SETUP.bat again. & pause & exit /b 1)

rem ---- 3. PDF folder -----------------------------------------------------------
echo.
:askfolder
set "PDFDIR="
set /p "PDFDIR=  Folder holding the PDFs to index (subfolders are included): "
if not defined PDFDIR goto askfolder
set "PDFDIR=!PDFDIR:"=!"
if not exist "!PDFDIR!\" (echo  That folder does not exist. & goto askfolder)
set "PDFDIRJ=!PDFDIR:\=/!"

rem ---- where to keep the index ---------------------------------------------
rem The index is large and rewritten on every update, so it is not allowed in a
rem synced folder (OneDrive, Google Drive, Dropbox, iCloud).
set "SYNCED=onedrive google dropbox icloud"
set "PROGSYNC="
echo %~dp0| findstr /i "%SYNCED%" >nul && set "PROGSYNC=1"
echo.
echo  The index file will be large (roughly 10-20%% of the collection size) and is
echo  rewritten on every update, so it may not live in OneDrive, Google Drive or similar.
:askdb
set "DBDIR="
if defined PROGSYNC (
    echo  This program folder is itself inside a synced folder, so the index must go elsewhere.
    set /p "DBDIR=  Index folder (e.g. C:\PDFSearchIndex): "
    if not defined DBDIR goto askdb
) else (
    set /p "DBDIR=  Index folder [Enter = the index\ folder beside the program]: "
)
if not defined DBDIR (
    set "DBJ=index/index.db"
    goto dbdone
)
set "DBDIR=!DBDIR:"=!"
echo !DBDIR!| findstr /i "%SYNCED%" >nul && (echo  That is a synced folder. Choose one that is not synced. & goto askdb)
if not exist "!DBDIR!\" mkdir "!DBDIR!" 2>nul
if not exist "!DBDIR!\" (echo  Could not create that folder. & goto askdb)
set "DBJ=!DBDIR:\=/!/index.db"
:dbdone

rem ---- 4. Tesseract ------------------------------------------------------------
set "TESS="
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" set "TESS=%ProgramFiles%\Tesseract-OCR"
if exist "%LocalAppData%\Programs\Tesseract-OCR\tesseract.exe" set "TESS=%LocalAppData%\Programs\Tesseract-OCR"
if not defined TESS (
    echo.
    echo  Tesseract OCR lets PDFSearch read scanned PDFs that have no text layer.
    choice /c YN /n /m "  Install Tesseract OCR now? [Y/N] "
    if not errorlevel 2 (
        winget install --id UB-Mannheim.TesseractOCR -e --accept-source-agreements --accept-package-agreements
        if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" set "TESS=%ProgramFiles%\Tesseract-OCR"
        if exist "%LocalAppData%\Programs\Tesseract-OCR\tesseract.exe" set "TESS=%LocalAppData%\Programs\Tesseract-OCR"
    )
)
set "TESSJ="
if defined TESS set "TESSJ=!TESS:\=/!"

rem ---- write config\config.json -------------------------------------------------------
if not exist "config" mkdir config
(
  echo {
  echo   "roots": ["!PDFDIRJ!"],
  echo   "db": "!DBJ!",
  echo   "ocr": false,
  echo   "ocr_language": "eng",
  echo   "tesseract": "!TESSJ!",
  echo   "open_command": null,
  echo   "port": 5055,
  echo   "extensions": [".pdf"]
  echo }
) > config\config.json
echo.
echo  config\config.json written: indexing !PDFDIR!  -  index at !DBJ!

rem ---- 5. Windows Terminal (optional) -------------------------------------------
rem PDFSearch-RUN.bat opens the server window in Windows Terminal when it is
rem installed, so the address in the banner is Ctrl+clickable; the classic console
rem cannot show links. It is included on most Windows 11 PCs but not all (in-place
rem upgrades often lack it). Per-user winget install; nothing breaks without it.
set "WT="
if exist "%LocalAppData%\Microsoft\WindowsApps\wt.exe" set "WT=1"
if not defined WT for /f "delims=" %%W in ('where wt.exe 2^>nul') do set "WT=1"
if not defined WT (
    echo.
    echo  Windows Terminal is not installed. With it, the server window shows the
    echo  address http://localhost:5055/ as a link you can Ctrl+click.
    choice /c YN /n /m "  Install Windows Terminal now? [Y/N] "
    if not errorlevel 2 (
        winget install --id Microsoft.WindowsTerminal -e --accept-source-agreements --accept-package-agreements
        if exist "%LocalAppData%\Microsoft\WindowsApps\wt.exe" (echo  Windows Terminal installed.) else (echo  Windows Terminal not found after installation; PDFSearch still works, in the classic console.)
    )
)

rem ---- 6. desktop shortcut -----------------------------------------------------
rem tools\install-desktop-shortcut.bat asks Windows where the desktop is (it may be
rem redirected into OneDrive on a managed PC) and prints its own result line.
call "%~dp0tools\install-desktop-shortcut.bat" /quiet

rem ---- 7. automatic updates ----------------------------------------------
echo.
echo  Registering automatic index updates (every 2 hours, and 5 minutes after logon) ...
rem tools\install-auto-update-task.bat tries the logon job three ways (schtasks,
rem PowerShell scoped to this user, then a Startup-folder shortcut), so a managed
rem PC that refuses logon tasks still gets one. It prints its own result lines.
call "%~dp0tools\install-auto-update-task.bat" /quiet
if errorlevel 2 echo  (Run tools\install-auto-update-task.bat again later, or update the index by hand.)

rem ---- 8. start ----------------------------------------------------------------
echo.
echo  Setup complete. Starting PDFSearch; click "Update index" on the page to build the index.
echo  (On later days just use the desktop shortcut.)
echo.
pause
start "PDF SEARCH SERVER" cmd /c "%~dp0PDFSearch-RUN.bat"
exit /b 0

:findpython
set "PY="
for %%P in ("%LocalAppData%\Programs\Python\Python313\python.exe" "%LocalAppData%\Programs\Python\Python312\python.exe" "%LocalAppData%\Programs\Python\Python311\python.exe" "%ProgramFiles%\Python313\python.exe" "%ProgramFiles%\Python312\python.exe" "%ProgramFiles%\Python311\python.exe") do (
    if not defined PY if exist "%%~P" set "PY=%%~P"
)
if not defined PY for /f "delims=" %%P in ('where python 2^>nul') do if not defined PY if /i not "%%~dpP"=="%LocalAppData%\Microsoft\WindowsApps\" set "PY=%%~P"
exit /b 0
