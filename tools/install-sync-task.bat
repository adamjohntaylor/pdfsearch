@echo off
setlocal
rem Registers the job that keeps the research VM's copy of the PDF collection in step with OneDrive:
rem   "PDFSearch sync PDFs to VM 2-hourly"  - every 2 hours from 08:00, runs tools\sync-pdfs.bat
rem The VM's own index timer runs at half past every hour, so a PDF added to OneDrive is
rem searchable on the server within about two and a half hours at most. Needs the VPN and this
rem machine's SSH key for the VM; a run without them does nothing and the next one catches up.
rem
rem No administrator rights are needed (an ordinary 2-hourly task, as for the index update).
rem Usage:  install-sync-task.bat   once, on the machine that holds the collection (one machine only:
rem                                 two machines mirroring the same folder would fight over deletions)
rem Remove with:  schtasks /Delete /TN "PDFSearch sync PDFs to VM 2-hourly" /F

set "TASK=%~dp0sync-pdfs.bat"
schtasks /Create /F /TN "PDFSearch sync PDFs to VM 2-hourly" /SC HOURLY /MO 2 /ST 08:00 /IT /TR "\"%TASK%\"" >nul 2>&1
if errorlevel 1 (
    echo  Could not register the task on this computer. Run tools\sync-pdfs.bat by hand after adding PDFs,
    echo  or PDFSearch-DEPLOY.bat, which mirrors as part of a deploy.
    pause
    exit /b 1
)
echo  2-hourly PDF mirror to the VM registered in Task Scheduler.
echo  Check with:  schtasks /Query /TN "PDFSearch sync PDFs to VM 2-hourly"
echo  Log:         index\sync-pdfs.log
pause
exit /b 0
