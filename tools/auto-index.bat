@echo off
rem Unattended incremental index update, run by the Windows Task Scheduler (at logon and every 2 hours).
rem Output is appended to index\auto-index.log (the index folder, one level up).
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" exit /b 1
if not exist "index" mkdir "index"
rem Keep the log from growing without bound: once it passes about 1 MB, the previous log is
rem replaced by it and a fresh one is started (so at most two files, ~2 MB, are ever kept).
if exist "index\auto-index.log" for %%A in ("index\auto-index.log") do if %%~zA GTR 1000000 move /y "index\auto-index.log" "index\auto-index.previous.log" >nul
echo ==== %date% %time% >> "index\auto-index.log"
".venv\Scripts\python.exe" app\indexer.py >> "index\auto-index.log" 2>&1
