@echo off
rem install-desktop-shortcut.bat -- put (or refresh) the PDFSearch shortcut on the desktop.
rem
rem Creates PDFSearch.lnk on this user's desktop pointing at ..\PDFSearch-RUN.bat,
rem replacing any earlier shortcut of that name (e.g. one that still targets a
rem renamed or moved batch file). Windows is asked where the desktop is, since on
rem a managed PC it may be redirected into OneDrive. No administrator rights needed.
rem
rem Run it again whenever the program folder moves or the launcher is renamed.
rem Called by PDFSearch-SETUP.bat; usable on its own (double-click).
rem   /quiet   no pause at the end (used by setup)
rem Exit code: 0 = shortcut written, 1 = could not write it.
rem
rem To remove the shortcut: delete PDFSearch.lnk from the desktop.
setlocal
set "TARGET=%~dp0..\PDFSearch-RUN.bat"
for %%I in ("%TARGET%") do set "TARGET=%%~fI"
for %%I in ("%~dp0..") do set "WORKDIR=%%~fI"
if not exist "%TARGET%" (
    echo  Cannot find %TARGET%
    if /i not "%~1"=="/quiet" pause
    exit /b 1
)
set "LNK="
for /f "usebackq delims=" %%L in (`powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\PDFSearch.lnk'); $s.TargetPath='%TARGET%'; $s.WorkingDirectory='%WORKDIR%'; $s.IconLocation='%SystemRoot%\System32\shell32.dll,22'; $s.Description='PDFSearch - search the PDF collection'; $s.Save(); $s.FullName" 2^>nul`) do set "LNK=%%L"
if defined LNK if exist "%LNK%" (
    echo  Desktop shortcut created: %LNK%
    echo  It starts %TARGET%
    if /i not "%~1"=="/quiet" pause
    exit /b 0
)
echo  Could not create the desktop shortcut; start PDFSearch with PDFSearch-RUN.bat.
if /i not "%~1"=="/quiet" pause
exit /b 1
