@echo off
:: PDFSearch-CLONE.cmd  -  the one file to give a colleague.
:: Double-click: it opens a normal (non-elevated) PowerShell window, clones PDFSearch
:: from GitHub into  C:\Users\<you>\Utilities\PDFSearch  and offers to run the setup.
:: Works on a university-managed PC: nothing here needs administrator rights.
:: If the folder already exists it is updated with "git pull" instead (day to day, use
:: PDFSearch-UPDATE.bat in the program folder for that).
:: Needs Git for Windows (https://git-scm.com/download/win or the Software Center).
:: The repository is private: a GitHub sign-in window may appear on first use; sign in
:: with the GitHub account that has been given access.
:: Source: https://github.com/adamjohntaylor/pdfsearch

powershell.exe -NoProfile -ExecutionPolicy Bypass -NoExit -Command ^
  "$repo = 'https://github.com/adamjohntaylor/pdfsearch.git';" ^
  "$dest = Join-Path $env:USERPROFILE 'Utilities\PDFSearch';" ^
  "Write-Host 'PDFSearch - get the program from GitHub' -ForegroundColor Cyan;" ^
  "Write-Host ('Destination: ' + $dest);" ^
  "Write-Host '';" ^
  "if (-not (Get-Command git -ErrorAction SilentlyContinue)) {" ^
  "  Write-Host 'Git is not installed or not on your PATH.' -ForegroundColor Red;" ^
  "  Write-Host 'Install Git for Windows from https://git-scm.com/download/win (or the Software Center), then run this file again.';" ^
  "  return }" ^
  "if (Test-Path (Join-Path $dest '.git')) {" ^
  "  Write-Host 'PDFSearch is already here - fetching the latest version ...' -ForegroundColor Yellow;" ^
  "  git -C $dest pull --ff-only;" ^
  "  if ($LASTEXITCODE -ne 0) { Write-Host 'git pull failed - see the message above.' -ForegroundColor Red; return } }" ^
  "elseif (Test-Path $dest) {" ^
  "  Write-Host 'That folder exists but is not a PDFSearch checkout. Move or rename it, then run this file again.' -ForegroundColor Red;" ^
  "  return }" ^
  "else {" ^
  "  New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null;" ^
  "  Write-Host 'Cloning (a GitHub sign-in window may appear) ...';" ^
  "  git clone $repo $dest;" ^
  "  if ($LASTEXITCODE -ne 0) { Write-Host 'git clone failed - see the message above.' -ForegroundColor Red; return } }" ^
  "Write-Host '';" ^
  "Write-Host ('PDFSearch is in ' + $dest) -ForegroundColor Green;" ^
  "if (Test-Path (Join-Path $dest 'config\config.json')) {" ^
  "  Write-Host 'It is already set up on this computer; start it with the desktop shortcut or PDFSearch-RUN.bat.';" ^
  "  return }" ^
  "$run = Read-Host 'Run PDFSearch-SETUP.bat now to finish the installation? [Y/N]';" ^
  "if ($run -match '^[Yy]') { Start-Process -FilePath (Join-Path $dest 'PDFSearch-SETUP.bat') -WorkingDirectory $dest }" ^
  "else { Write-Host 'When ready, double-click PDFSearch-SETUP.bat in that folder.' }"
