@echo off
rem Unattended incremental index update, run by the Windows Task Scheduler (at logon and every 2 hours).
rem Output is appended to auto-index.log beside this file.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 1
echo ==== %date% %time% >> auto-index.log
".venv\Scripts\python.exe" indexer.py >> auto-index.log 2>&1
