@echo off
setlocal
rem Registers the jobs that keep the PDFSearch index current while you are
rem logged on (a network or OneDrive collection needs your session):
rem   "PDFSearch update 2-hourly"   - every 2 hours from 08:00
rem   "PDFSearch update at logon"   - 5 minutes after you log on
rem A run that falls while the PC is asleep is simply skipped; the next one catches up.
rem
rem No administrator rights are needed. The 2-hourly job is an ordinary
rem Task Scheduler task. The logon job is tried three ways, because a
rem university-managed or otherwise locked-down PC lets a standard user
rem create a 2-hourly task but refuses a logon trigger through schtasks:
rem   1. schtasks /SC ONLOGON               (works for administrators)
rem   2. Register-ScheduledTask -AtLogOn    (scoped to this user; works on some managed PCs)
rem   3. a shortcut in this user's Startup folder that waits 5 minutes
rem      and runs the update minimised      (always allowed)
rem
rem Usage:  install-auto-update-task.bat          run once per machine (and again if the folder moves)
rem         install-auto-update-task.bat /quiet   as called by PDFSearch-SETUP.bat: no pause at the end
rem Exit code: 0 = both updates in place, 1 = only the 2-hourly task, 2 = neither.
rem
rem Remove with:
rem   schtasks /Delete /TN "PDFSearch update at logon" /F
rem   schtasks /Delete /TN "PDFSearch update 2-hourly" /F
rem   del "%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\PDFSearch update at logon.lnk"

set "QUIET="
if /i "%~1"=="/quiet" set "QUIET=1"
set "TASK=%~dp0auto-index.bat"
set "STARTLNK=%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\PDFSearch update at logon.lnk"
set "T1="
set "T2="

rem ---- 2-hourly: plain Task Scheduler job, allowed for standard users -----------
schtasks /Create /F /TN "PDFSearch update 2-hourly" /SC HOURLY /MO 2 /ST 08:00 /IT /TR "\"%TASK%\"" >nul 2>&1 && set "T2=1"

rem ---- at logon, attempt 1: schtasks (administrators) ------------------------
schtasks /Create /F /TN "PDFSearch update at logon" /SC ONLOGON /DELAY 0005:00 /IT /TR "\"%TASK%\"" >nul 2>&1 && set "T1=schtasks"

rem ---- at logon, attempt 2: PowerShell, trigger scoped to this user ----------
if not defined T1 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$a = New-ScheduledTaskAction -Execute \"%TASK%\"; $t = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; $t.Delay = 'PT5M'; Register-ScheduledTask -TaskName 'PDFSearch update at logon' -Action $a -Trigger $t -Force -ErrorAction Stop | Out-Null; exit 0" >nul 2>&1 && set "T1=powershell"
)

rem ---- at logon, attempt 3: Startup-folder shortcut (always allowed) ---------
if not defined T1 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup') + '\PDFSearch update at logon.lnk'); $s.TargetPath = 'cmd.exe'; $s.Arguments = '/c timeout /t 300 /nobreak >nul & call \"%TASK%\"'; $s.WorkingDirectory = '%~dp0..'; $s.WindowStyle = 7; $s.Description = 'PDFSearch index update, 5 minutes after logon'; $s.Save()" >nul 2>&1
    if exist "%STARTLNK%" set "T1=startup"
)
rem A Task Scheduler logon job makes an older Startup shortcut redundant.
if "%T1%"=="schtasks"   if exist "%STARTLNK%" del "%STARTLNK%" 2>nul
if "%T1%"=="powershell" if exist "%STARTLNK%" del "%STARTLNK%" 2>nul

rem ---- report -------------------------------------------------------------------
if not defined QUIET echo.
if defined T2 (echo  2-hourly index update registered in Task Scheduler.) else (echo  Could not register the 2-hourly task on this computer.)
if "%T1%"=="schtasks"   echo  Logon index update registered in Task Scheduler.
if "%T1%"=="powershell" echo  Logon index update registered in Task Scheduler (for this user account).
if "%T1%"=="startup"    echo  Logon index update placed in your Startup folder (this computer does not allow logon tasks in Task Scheduler).
if not defined T1       echo  A logon update is not possible on this computer; the 2-hourly task covers it.
if not defined T2 if not defined T1 echo  The index can still be updated with the "Update index" button or tools\index.bat.

set "RC=0"
if not defined T1 set "RC=1"
if not defined T2 set "RC=2"
if not defined QUIET (
    echo.
    echo  Check with:  schtasks /Query /TN "PDFSearch update 2-hourly"
    pause
)
exit /b %RC%
