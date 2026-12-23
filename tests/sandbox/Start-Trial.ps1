# Start-Trial.ps1 - try the release's setup on a clean Windows, in Windows Sandbox (1.13.0).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tests\sandbox\Start-Trial.ps1
#
# Builds the release zip, makes the invented PDFs, starts Windows Sandbox on them and waits. In the sandbox,
# wrapper.ps1 makes a standard user and runs trial.cmd as that user, then as the sandbox's administrator:
# the zip is unzipped, PDFSearch-SETUP.bat is run without questions, the invented PDFs are indexed with OCR,
# PDFSearch is started as the desktop shortcut starts it, and it is asked for a page of text and a scanned page.
# The sandbox has no Python, no Tesseract, no winget and no Visual C++ runtime, so the downloads are what is tried;
# the winget ways are not. Nothing of the real collection or index goes in.
#
# Needs: the Windows Sandbox feature (on already on the University laptop; turning it on needs an administrator),
# the .venv of this copy, and the internet. Takes about five minutes. Close the sandbox window afterwards.
#
#   -Work FOLDER    where the trial's files and logs go (default: a new folder under TEMP)
#   -Minutes N      how long to wait (default 45)
#
# Exit code: 0 = both trials passed; 1 = one did not, or the sandbox did not finish.

param([string]$Work = "", [int]$Minutes = 45)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Py)) { throw "No .venv here: this needs the program's own Python." }
if (-not (Test-Path -LiteralPath (Join-Path $env:WINDIR "System32\WindowsSandbox.exe"))) { throw "Windows Sandbox is not turned on on this computer." }
if (-not $Work) { $Work = Join-Path $env:TEMP ("pdfsearch-sandbox-" + (Get-Date -Format "yyyyMMdd-HHmmss")) }
$In = Join-Path $Work "in"
$Out = Join-Path $Work "out"
New-Item -ItemType Directory -Path $In, $Out -Force | Out-Null

Write-Host "Building the release ..."
& $Py -B (Join-Path $Root "tools\make_release.py")
if ($LASTEXITCODE -ne 0) { throw "make_release.py failed" }
$Version = (& $Py -B (Join-Path $Root "tools\make_release.py") --version).Trim()
Copy-Item -LiteralPath (Join-Path $Root "dist\PDFSearch-$Version.zip") -Destination $In
& $Py -B (Join-Path $Root "tools\make-test-pdfs.py") (Join-Path $In "pdfs") | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "trial.cmd"), (Join-Path $PSScriptRoot "wrapper.ps1") -Destination $In

$wsb = Join-Path $Work "trial.wsb"
@"
<Configuration>
  <Networking>Enable</Networking>
  <MappedFolders>
    <MappedFolder><HostFolder>$In</HostFolder><SandboxFolder>C:\in</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$Out</HostFolder><SandboxFolder>C:\out</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder>
  </MappedFolders>
  <LogonCommand><Command>powershell -NoProfile -ExecutionPolicy Bypass -File C:\in\wrapper.ps1</Command></LogonCommand>
</Configuration>
"@ | Set-Content -LiteralPath $wsb -Encoding ASCII

Write-Host "Starting Windows Sandbox with PDFSearch $Version. Logs: $Out"
Start-Process -FilePath $wsb
$until = (Get-Date).AddMinutes($Minutes)
$shown = 0
while ((Get-Date) -lt $until -and -not (Test-Path -LiteralPath (Join-Path $Out "DONE"))) {
    Start-Sleep -Seconds 10
    $log = Join-Path $Out "wrapper.log"
    if (Test-Path -LiteralPath $log) {
        $lines = @(Get-Content -LiteralPath $log)
        for (; $shown -lt $lines.Count; $shown++) { Write-Host ("  " + $lines[$shown]) }
    }
}

# What each trial must have said.
$must = "RESULT check-before exit=1", "RESULT setup exit=0", "RESULT check-after exit=0", "RESULT index exit=0",
        "RESULT server up=1", "RESULT search-text found", "RESULT search-ocr found Scan1999"
$ok = Test-Path -LiteralPath (Join-Path $Out "DONE")
if (-not $ok) { Write-Host "The sandbox did not finish in $Minutes minutes." -ForegroundColor Red }
foreach ($who in "tester", "admin") {
    $log = Join-Path $Out "$who\trial.log"
    Write-Host ""
    Write-Host "--- as $who" -ForegroundColor Cyan
    if (-not (Test-Path -LiteralPath $log)) { Write-Host "  no log" -ForegroundColor Red; $ok = $false; continue }
    $text = Get-Content -LiteralPath $log
    $text | Where-Object { $_ -like "RESULT*" } | ForEach-Object { Write-Host ("  " + $_.Trim()) }
    foreach ($m in $must) {
        if (-not ($text | Where-Object { $_ -like "$m*" })) { Write-Host ("  MISSING: " + $m) -ForegroundColor Red; $ok = $false }
    }
}
Write-Host ""
if ($ok) { Write-Host "Both trials passed. Close the sandbox window." -ForegroundColor Green; exit 0 }
Write-Host "The trial did not pass. The logs are in $Out" -ForegroundColor Red
exit 1
