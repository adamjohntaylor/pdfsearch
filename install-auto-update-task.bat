@echo off
rem Registers two Task Scheduler jobs that keep the PDFSearch index current
rem while Hannah is awake and you are logged on (the O: drive needs your session):
rem   "PDFSearch update at logon"   - 5 minutes after you log on
rem   "PDFSearch update 2-hourly"   - every 2 hours from 08:00
rem A run that falls while the PC is asleep is simply skipped; the next one catches up.
rem Run once; running again replaces both. Remove with:
rem   schtasks /Delete /TN "PDFSearch update at logon" /F
rem   schtasks /Delete /TN "PDFSearch update 2-hourly" /F
schtasks /Create /F /TN "PDFSearch update at logon" /SC ONLOGON /DELAY 0005:00 /IT ^
  /TR "\"%~dp0auto-index.bat\""
schtasks /Create /F /TN "PDFSearch update 2-hourly" /SC HOURLY /MO 2 /ST 08:00 /IT ^
  /TR "\"%~dp0auto-index.bat\""
echo.
echo Done. Check with:  schtasks /Query /TN "PDFSearch update 2-hourly"
pause
