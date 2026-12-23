@echo off
rem set-folder-icon.bat -- give the PDFSearch program folder PDFSearch's icon in Explorer (1.12.2).
rem
rem Writes desktop.ini in the program folder, naming images\PDFSearch.ico by a path
rem relative to the folder, so the same file is right wherever the folder is and
rem after it moves. Windows reads desktop.ini only in a folder marked read-only,
rem so the folder is marked so (this does not stop files in it being changed).
rem desktop.ini is made here and not kept in git: Windows rewrites it when the
rem folder's view is customised, and git cannot carry the folder's mark.
rem No administrator rights needed.
rem
rem Called by PDFSearch-RUN.bat when there is no desktop.ini yet; usable on its
rem own (double-click) to put the icon back. Explorer may show the old icon until
rem the folder's parent is refreshed (F5) or Windows is signed in to again.
rem   /quiet   no messages and no pause (used by the launcher)
rem Exit code: 0 = written, 1 = could not.
rem
rem To remove the icon: delete desktop.ini (a hidden system file) from the folder.
setlocal
set "QUIET="
for %%A in (%*) do if /i "%%~A"=="/quiet" set "QUIET=1"
for %%I in ("%~dp0..") do set "FOLDER=%%~fI"
if not exist "%FOLDER%\images\PDFSearch.ico" (
    if not defined QUIET echo  Cannot find %FOLDER%\images\PDFSearch.ico
    if not defined QUIET pause
    exit /b 1
)
if exist "%FOLDER%\desktop.ini" attrib -s -h -r "%FOLDER%\desktop.ini" >nul 2>&1
(
    echo [.ShellClassInfo]
    echo IconResource=images\PDFSearch.ico,0
) > "%FOLDER%\desktop.ini" 2>nul
if errorlevel 1 (
    if not defined QUIET echo  Could not write %FOLDER%\desktop.ini
    if not defined QUIET pause
    exit /b 1
)
attrib +s +h "%FOLDER%\desktop.ini" >nul 2>&1
attrib +r "%FOLDER%" >nul 2>&1
if not defined QUIET echo  Folder icon set for %FOLDER%
if not defined QUIET pause
exit /b 0
