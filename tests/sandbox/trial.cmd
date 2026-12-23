@echo off
rem trial.cmd NAME - try the release's setup as the user running this; results in C:\trial\out\NAME.
rem Run inside Windows Sandbox by wrapper.ps1, which tests\sandbox\Start-Trial.ps1 puts there. Each step ends
rem with a line beginning RESULT, which Start-Trial.ps1 reads.
setlocal
set "NAME=%~1"
set "OUT=C:\trial\out\%NAME%"
mkdir "%OUT%" 2>nul
set "LOG=%OUT%\trial.log"
echo === trial as %USERNAME% started %DATE% %TIME% > "%LOG%"
whoami /groups | findstr /i "S-1-5-32-544 S-1-16-" >> "%LOG%" 2>&1
echo --- before: winget, python, tesseract on PATH >> "%LOG%"
where winget >> "%LOG%" 2>&1
where python >> "%LOG%" 2>&1
where tesseract >> "%LOG%" 2>&1
dir /b "%LocalAppData%\Programs" >> "%LOG%" 2>&1
dir /b "%ProgramFiles%\Tesseract-OCR\tesseract.exe" >> "%LOG%" 2>&1

echo --- unzip >> "%LOG%"
mkdir "%USERPROFILE%\Utilities" 2>nul
set "ZIP="
for %%Z in (C:\trial\in\PDFSearch-*.zip) do set "ZIP=%%Z"
for %%Z in ("%ZIP%") do set "REL=%%~nZ"
powershell -NoProfile -Command "Expand-Archive -LiteralPath '%ZIP%' -DestinationPath $env:USERPROFILE\Utilities -Force" >> "%LOG%" 2>&1
mkdir "%USERPROFILE%\Documents\Papers" 2>nul
xcopy /y /q C:\trial\in\pdfs\*.pdf "%USERPROFILE%\Documents\Papers\" >> "%LOG%" 2>&1
cd /d "%USERPROFILE%\Utilities\%REL%"
if errorlevel 1 (echo UNZIP FAILED >> "%LOG%" & goto done)

set "PDFSEARCH_SETUP_PDFS=%USERPROFILE%\Documents\Papers"
set "PDFSEARCH_SETUP_OCR=yes"
set "PDFSEARCH_SETUP_NOSTART=1"

echo --- 1. SETUP /check before anything is installed (expect exit 1) >> "%LOG%"
call PDFSearch-SETUP.bat /check >> "%LOG%" 2>&1
echo RESULT check-before exit=%errorlevel% >> "%LOG%"

echo --- 2. SETUP %TIME% >> "%LOG%"
call PDFSearch-SETUP.bat >> "%LOG%" 2>&1
echo RESULT setup exit=%errorlevel% %TIME% >> "%LOG%"

echo --- 3. SETUP /check afterwards (expect exit 0) >> "%LOG%"
call PDFSearch-SETUP.bat /check >> "%LOG%" 2>&1
echo RESULT check-after exit=%errorlevel% >> "%LOG%"

echo --- config.json >> "%LOG%"
type config\config.json >> "%LOG%" 2>&1
echo --- desktop shortcut, tasks >> "%LOG%"
dir /b "%USERPROFILE%\Desktop" >> "%LOG%" 2>&1
schtasks /query /fo csv /nh 2>nul | findstr /i pdfsearch >> "%LOG%"

echo --- 4. index with OCR %TIME% >> "%LOG%"
".venv\Scripts\python.exe" -B app\indexer.py --ocr >> "%LOG%" 2>&1
echo RESULT index exit=%errorlevel% %TIME% >> "%LOG%"

echo --- 5. start as the shortcut does (PDFSearch-RUN.bat), then ask it >> "%LOG%"
call PDFSearch-RUN.bat
set "UP="
for /l %%i in (1,1,40) do if not defined UP (
    curl -s -m 3 -o "%OUT%\status.json" http://localhost:5055/status && set "UP=1"
    if not defined UP timeout /t 2 /nobreak >nul
)
echo RESULT server up=%UP% >> "%LOG%"
type "%OUT%\status.json" >> "%LOG%" 2>&1
echo. >> "%LOG%"
curl -s -m 20 -o "%OUT%\search-text.html" "http://localhost:5055/?q=pastoral+w/5+power"
curl -s -m 20 -o "%OUT%\search-ocr.html" "http://localhost:5055/?q=shepherd+w/3+metaphor"
curl -s -m 20 -o "%OUT%\issues.html" "http://localhost:5055/issues"
findstr /c:"Foucault2007" "%OUT%\search-text.html" >nul && (echo RESULT search-text found Foucault2007 >> "%LOG%") || (echo RESULT search-text NOT FOUND >> "%LOG%")
findstr /c:"Scan1999" "%OUT%\search-ocr.html" >nul && (echo RESULT search-ocr found Scan1999 >> "%LOG%") || (echo RESULT search-ocr NOT FOUND >> "%LOG%")
findstr /c:"Tiny2001" "%OUT%\search-ocr.html" >nul && (echo RESULT search-ocr found Tiny2001 >> "%LOG%") || (echo RESULT search-ocr Tiny2001 NOT FOUND >> "%LOG%")
timeout /t 6 /nobreak >nul
echo --- processes >> "%LOG%"
tasklist /fi "username eq %USERNAME%" /fo csv /nh | findstr /i "python msedge" >> "%LOG%" 2>&1
echo --- folder icon >> "%LOG%"
attrib desktop.ini >> "%LOG%" 2>&1
type desktop.ini >> "%LOG%" 2>&1
:done
echo === finished %TIME% >> "%LOG%"
echo done > "%OUT%\DONE"
