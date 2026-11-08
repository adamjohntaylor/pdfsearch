# deploy.ps1 - put PDFSearch on the UniMelb research VM: copy the program, mirror the PDF collection,
# run server\remote_setup.sh there. Run via PDFSearch-DEPLOY.bat in the program folder. Needs the
# University VPN (or campus network) and an SSH key for attaylo@172.26.148.156 (the same key that
# mounts the SSHFS drive). Re-run any time: the VM's config.json and index are left alone.
#
# The collection is mirrored by tools\sync-pdfs.ps1 (robocopy /MIR onto the SSHFS drive Q:), the same
# script the scheduled task "PDFSearch sync PDFs to VM 2-hourly" runs (tools\install-sync-task.bat), so
# after the first run only new and changed PDFs travel. Without the drive the program is still deployed.

$ErrorActionPreference = "Continue"   # every step checks $LASTEXITCODE itself; stderr chatter from ssh/git must not abort the run
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")
$src = (Get-Location).Path

$server   = "172.26.148.156"          # rs-l-e4ji5i.desktop.cloud.unimelb.edu.au
$user     = "attaylo"
$slug     = "pdfsearch"
$pdfDrive = "Q:"                      # SSHFS mount of the VM home folder; the mirror itself is tools\sync-pdfs.ps1

$host.UI.RawUI.WindowTitle = "PDFSearch - deploy to the research VM"
Write-Host ""
Write-Host "PDFSearch - deploy to $user@$server" -ForegroundColor Cyan
Write-Host "Program: $src"
Write-Host ""

# 0. Warn if the working copy is ahead of GitHub: the deploy copies the working tree, so the VM can
#    otherwise end up running code that the other machines never see.
if (Get-Command git -ErrorAction SilentlyContinue) {
    $pending = git status --porcelain 2>$null
    if ($pending) { Write-Host "Note: uncommitted changes are being deployed; run PDFSearch-PUSH.bat afterwards." -ForegroundColor Yellow }
}

# 1. Can we reach the VM?
ssh -o BatchMode=yes -o ConnectTimeout=10 "$user@$server" "echo CONNECTED" | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host "ssh failed - is the VPN connected, and does this machine's key open $server ?" -ForegroundColor Red; exit 1 }

# 2. Stage a clean copy of the program and send it.
$stage = Join-Path $env:TEMP "$slug-deploy"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
robocopy $src $stage /E /NFL /NDL /NJH /NJS /XD .venv .git __pycache__ index transcribed .claude /XF config.json *.pyc *.log *.lock | Out-Null
if ($LASTEXITCODE -ge 8) { Write-Host "robocopy could not stage the program (code $LASTEXITCODE)." -ForegroundColor Red; exit 1 }
$commit = git -C $src rev-parse --short HEAD 2>$null
if ($commit) { Set-Content -Path (Join-Path $stage "DEPLOYED_COMMIT.txt") -Value "$commit$(if ($pending) {' (+uncommitted changes)'})" }
Write-Host "Copying the program ..."
ssh "$user@$server" "mkdir -p ~/$slug"
scp -q -r "$stage\*" "${user}@${server}:~/$slug/"
if ($LASTEXITCODE -ne 0) { Write-Host "scp reported errors; the health check below decides." -ForegroundColor Yellow }

# 3. Mirror the PDF collection onto the VM through the SSHFS drive (same script as the scheduled task).
Write-Host "Mirroring the PDF collection to the VM ..."
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "sync-pdfs.ps1")
if ($LASTEXITCODE -eq 3) { Write-Host "Mount the VM's home folder with sshfs-win as $pdfDrive and run tools\sync-pdfs.bat, or wait for the scheduled mirror." -ForegroundColor Yellow }

# 4. Install or update on the VM.
Write-Host "Running server/remote_setup.sh on the VM ..."
ssh "$user@$server" "bash ~/$slug/server/remote_setup.sh"
if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "Deployed. https://ataylor.apps.cloud.unimelb.edu.au/$slug/" -ForegroundColor Green
    Write-Host "First time only: ssh -t $user@$server ""sudo bash ~/$slug/server/server_bootstrap.sh""  (Apache, password, Tesseract)"
    Write-Host "Then open the page and click 'Update with OCR' once to build the index on the VM,"
    Write-Host "and run tools\install-sync-task.bat once on this machine so new PDFs keep flowing to it."
} else {
    Write-Host "remote_setup.sh reported a problem - see above." -ForegroundColor Red
    exit 1
}
