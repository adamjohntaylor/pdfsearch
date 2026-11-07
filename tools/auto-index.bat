@echo off
rem Unattended incremental index update, run by the Windows Task Scheduler (at logon and every 2 hours).
rem Output is appended to index\auto-index.log (the index folder, one level up).
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" exit /b 1
if not exist "index" mkdir "index"
echo ==== %date% %time% >> "index\auto-index.log"
".venv\Scripts\python.exe" app\indexer.py >> "index\auto-index.log" 2>&1
