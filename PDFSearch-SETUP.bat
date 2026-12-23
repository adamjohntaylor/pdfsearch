@echo off
rem PDFSearch-SETUP.bat - set PDFSearch up on this computer. No administrator rights needed.
rem
rem   PDFSearch-SETUP.bat          checks for the components PDFSearch runs on, installs the ones that
rem                                are missing, asks for the folders, and starts PDFSearch
rem   PDFSearch-SETUP.bat /check   only reports which components are here and which are missing;
rem                                installs and changes nothing
rem
rem The components (Python, Flask, PyMuPDF, SQLite, PDF.js, Tesseract OCR) are checked and installed by
rem tools\install-components.ps1; its first lines say where each comes from.
rem
rem Without questions (used to try a release on a clean computer): set these before starting it.
rem   PDFSEARCH_SETUP_PDFS      the folder holding the PDFs; setting it is what turns the questions off
rem   PDFSEARCH_SETUP_INDEX     the folder for the index (not set = index\ beside the program)
rem   PDFSEARCH_SETUP_OCR       yes = install Tesseract OCR if it is missing; anything else = do not
rem   PDFSEARCH_SETUP_NOSTART   set = do not start PDFSearch at the end
setlocal EnableDelayedExpansion
title PDFSearch setup
color 5F
cd /d "%~dp0"
set "UNATT="
if defined PDFSEARCH_SETUP_PDFS set "UNATT=1"

if /i "%~1"=="/check" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install-components.ps1" -CheckOnly
    set "RC=!errorlevel!"
    if not defined UNATT pause
    exit /b !RC!
)

echo.
echo  ===========================================================
echo   PDFSearch - setup on this computer
echo  ===========================================================
echo.
echo  This will:
echo    1. check for the open-source components PDFSearch runs on, and install the
echo       ones that are missing: Python, and in an environment of the program's own
echo       Flask and PyMuPDF
echo    2. offer to install Tesseract OCR for scanned PDFs
echo    3. ask which folder holds the PDFs to index
echo    4. ask where to keep the index
echo    5. put a PDFSearch shortcut on the desktop
echo    6. register automatic index updates (every 2 hours, and at logon)
echo    7. start PDFSearch
echo.
echo  No administrator rights are needed, so this also works on a university-managed
echo  computer (Python and Tesseract install per-user; the index update jobs run as you).
echo.

rem ---- guard: do not wipe an existing installation without consent ----------
if exist "index\index.db" (
    echo  An index already exists in this folder, so PDFSearch has been set up here before.
    echo  Continuing will DELETE that index and the Python environment and start again.
    echo.
    if defined UNATT (echo  Not done without being asked. Setup cancelled. & exit /b 1)
    choice /c YN /n /m "  Continue and start again? [Y/N] "
    if errorlevel 2 (echo  Setup cancelled. & pause & exit /b 0)
    del /q index\index.db index\index.db-wal index\index.db-shm auto-index.log 2>nul
)
if exist ".venv" (
    echo  Removing the Python environment copied from the other computer ...
    rmdir /s /q ".venv"
)
if exist "app\__pycache__" rmdir /s /q "app\__pycache__"

rem ---- 1 and 2. the components ---------------------------------------------------
rem tools\install-components.ps1 looks for each one, installs what is missing, prints a
rem table of what it found and writes where Python and Tesseract are to a file read here.
set "OCRARG=ask"
if defined UNATT set "OCRARG=no"
if /i "%PDFSEARCH_SETUP_OCR%"=="yes" set "OCRARG=yes"
if /i "%PDFSEARCH_SETUP_OCR%"=="no" set "OCRARG=no"
set "RES=%TEMP%\pdfsearch-setup-%RANDOM%.txt"
del "%RES%" 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install-components.ps1" -Ocr %OCRARG% -ResultFile "%RES%"
if errorlevel 1 (
    echo  Setup cannot go on until what is marked MISSING above is there.
    echo  Check the internet connection and run PDFSearch-SETUP.bat again.
    del "%RES%" 2>nul
    if not defined UNATT pause
    exit /b 1
)
set "PY="
set "TESS="
if exist "%RES%" for /f "usebackq tokens=1,* delims==" %%A in ("%RES%") do set "%%A=%%B"
del "%RES%" 2>nul

rem ---- 3. PDF folder -----------------------------------------------------------
echo.
if not defined UNATT goto askfolder
set "PDFDIR=%PDFSEARCH_SETUP_PDFS%"
set "PDFDIR=!PDFDIR:"=!"
if not exist "!PDFDIR!\" (echo  PDFSEARCH_SETUP_PDFS names a folder that does not exist: !PDFDIR! & exit /b 1)
goto havefolder
:askfolder
set "PDFDIR="
set /p "PDFDIR=  Folder holding the PDFs to index (subfolders are included): "
if not defined PDFDIR goto askfolder
set "PDFDIR=!PDFDIR:"=!"
if not exist "!PDFDIR!\" (echo  That folder does not exist. & goto askfolder)
:havefolder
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
if not defined UNATT goto askdb
set "DBDIR=%PDFSEARCH_SETUP_INDEX%"
if not defined DBDIR if defined PROGSYNC (echo  The program folder is synced: set PDFSEARCH_SETUP_INDEX to a folder that is not. & exit /b 1)
if not defined DBDIR (
    set "DBJ=index/index.db"
    goto dbdone
)
set "DBDIR=!DBDIR:"=!"
echo !DBDIR!| findstr /i "%SYNCED%" >nul && (echo  PDFSEARCH_SETUP_INDEX names a synced folder. & exit /b 1)
if not exist "!DBDIR!\" mkdir "!DBDIR!" 2>nul
if not exist "!DBDIR!\" (echo  Could not create !DBDIR! & exit /b 1)
set "DBJ=!DBDIR:\=/!/index.db"
goto dbdone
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

rem ---- Tesseract: found or installed above, or left out -------------------------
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

rem ---- 5. desktop shortcut -----------------------------------------------------
rem tools\install-desktop-shortcut.bat asks Windows where the desktop is (it may be
rem redirected into OneDrive on a managed PC) and prints its own result line.
call "%~dp0tools\install-desktop-shortcut.bat" /quiet

rem ---- 6. automatic updates ----------------------------------------------
echo.
echo  Registering automatic index updates (every 2 hours, and 5 minutes after logon) ...
rem tools\install-auto-update-task.bat tries the logon job three ways (schtasks,
rem PowerShell scoped to this user, then a Startup-folder shortcut), so a managed
rem PC that refuses logon tasks still gets one. It prints its own result lines.
call "%~dp0tools\install-auto-update-task.bat" /quiet
if errorlevel 2 echo  (Run tools\install-auto-update-task.bat again later, or update the index by hand.)

rem ---- 7. start ----------------------------------------------------------------
echo.
echo  Setup complete. PDFSearch opens in a window of its own; press "Update index" there to build the
echo  index. More folders can be added on its Settings page.
echo  (On later days just use the desktop shortcut.)
echo.
if not defined UNATT pause
if not defined PDFSEARCH_SETUP_NOSTART call "%~dp0PDFSearch-RUN.bat"
exit /b 0
