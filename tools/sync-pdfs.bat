@echo off
rem Unattended mirror of the PDF collection to the research VM, run by the Windows Task Scheduler
rem (every 2 hours; see install-sync-task.bat). Runs tools\sync-pdfs.ps1 -Log, which appends to
rem index\sync-pdfs.log. Double-click it to run a mirror by hand.
cd /d "%~dp0.."
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0sync-pdfs.ps1" -Log
