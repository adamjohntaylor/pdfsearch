# sync-pdfs.ps1 - mirror the PDF collection onto the research VM so the server can index it.
# Source: the "roots" in config\config.json (the OneDrive folder and its sub-folders, where PDFs are
# added by hand). Destination: Q:\PDFs, the SSHFS mount of ~/PDFs on the VM (the account's home, whatever its path).
# Run by tools\deploy.ps1 and by the scheduled task "PDFSearch sync PDFs to VM 2-hourly"
# (tools\install-sync-task.bat); output goes to index\sync-pdfs.log when run with -Log.
#
#   sync-pdfs.ps1          mirror now, report to the console
#   sync-pdfs.ps1 -Log     mirror, appending to index\sync-pdfs.log (the scheduled task)
#
# robocopy /MIR copies new and changed PDFs (by size and time) and deletes from the VM whatever has
# gone from the collection, sub-folders included, so the server's copy tracks OneDrive exactly.
# If Q: is not mounted (VPN off, PC just woken) the run ends quietly and the next one catches up.
param([switch]$Log)

$ErrorActionPreference = "Continue"   # every step checks $LASTEXITCODE itself; stderr chatter from ssh/git must not abort the run
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")

$pdfDrive = "Q:"              # sshfs-win: \\sshfs.k\attaylo@172.26.148.156 mapped as Q:
$pdfDest  = "$pdfDrive\PDFs"  # = ~/PDFs on the VM, the "roots" in server\config.server.json

$logFile = $null
if ($Log) {
    if (-not (Test-Path "index")) { New-Item -ItemType Directory "index" | Out-Null }
    $logFile = "index\sync-pdfs.log"
    if ((Test-Path $logFile) -and (Get-Item $logFile).Length -gt 1000000) { Move-Item -Force $logFile "index\sync-pdfs.previous.log" }
}
function Say($text, $colour = "Gray") {
    if ($logFile) { Add-Content -Path $logFile -Value $text } else { Write-Host $text -ForegroundColor $colour }
}

Say ("==== " + (Get-Date -Format "ddd dd MMM yyyy HH:mm:ss") + "  sync PDFs -> $pdfDest")

if (-not (Test-Path "$pdfDrive\")) {
    Say "$pdfDrive is not mounted (VPN off, or the drive has not reconnected); nothing was copied." "Yellow"
    exit 3
}

$cfg   = Get-Content "config\config.json" -Raw | ConvertFrom-Json
$roots = @($cfg.roots)
$worst = 0
foreach ($root in $roots) {
    if (-not (Test-Path -LiteralPath $root)) { Say "Skipping $root (not available on this machine)." "Yellow"; continue }
    # One root goes straight into PDFs\; several go into PDFs\<folder name>\ each.
    $dest = if ($roots.Count -eq 1) { $pdfDest } else { Join-Path $pdfDest (Split-Path $root -Leaf) }
    Say "Mirroring $root -> $dest"
    # /MIR = /E + /PURGE; /FFT tolerates the remote file system's 2-second timestamps; /R:2 /W:5 keep a
    # flaky link from stalling the job; /XJ ignores junctions; /NP no per-file progress; /NDL no folder list.
    $args = @($root, $dest, "*.pdf", "/MIR", "/FFT", "/XJ", "/R:2", "/W:5", "/NP", "/NDL", "/NJH")
    if ($logFile) { $args += @("/LOG+:$logFile") } else { $args += @("/NFL") }
    & robocopy @args | Out-Null
    $rc = $LASTEXITCODE          # 0 nothing to do, 1 copied, 2 extras removed, 3 both; 8+ = errors
    if ($rc -gt $worst) { $worst = $rc }
    if ($rc -ge 8) { Say "robocopy reported errors for $root (code $rc)." "Red" }
}
if ($worst -ge 8) { exit 1 }
Say "Done (robocopy code ${worst}: 0 = already in step, 1-3 = changes copied)." "Green"
exit 0
