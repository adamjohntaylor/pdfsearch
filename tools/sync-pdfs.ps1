# sync-pdfs.ps1 - mirror the PDF collection onto the research VM so the server can index it.
# Source: the "roots" in config\config.json (the OneDrive folder and its sub-folders, where PDFs are
# added by hand). Destination: ~/PDFs on the VM (the account's home, whatever its path).
# Run by tools\deploy.ps1 and by the scheduled task "PDFSearch sync PDFs to VM 2-hourly"
# (tools\install-sync-task.bat); output goes to index\sync-pdfs.log when run with -Log.
#
#   sync-pdfs.ps1          mirror now, report to the console
#   sync-pdfs.ps1 -Log     mirror, appending to index\sync-pdfs.log (the scheduled task)
#
# How: one ssh call lists what the VM has (name, size, modified time); that is compared with the
# local folder; the new and changed files go up as a single tar stream per batch of 250 through
# ssh (Windows' built-in tar.exe and ssh.exe, nothing to install); files gone from the collection
# are deleted on the VM. Nothing goes through the SSHFS drive, which robocopy was found to hang on
# (8 Nov 2026). Needs the VPN and an SSH key for the VM; without them the run ends with exit 3 and
# the next scheduled run catches up.
param([switch]$Log)

$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [Text.Encoding]::UTF8   # ssh output (the VM's file names) is UTF-8; without this accented names are garbled and never match   # every step checks exit codes itself; stderr chatter from ssh must not abort the run
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")

$server    = "172.26.148.156"          # rs-l-e4ji5i.desktop.cloud.unimelb.edu.au
$user      = "attaylo"
$target    = "$user@$server"
$remoteDir = 'PDFs'                    # under the VM account's home: the "roots" in server\config.server.json
$batchSize = 250

$logFile = $null
if ($Log) {
    if (-not (Test-Path "index")) { New-Item -ItemType Directory "index" | Out-Null }
    $logFile = "index\sync-pdfs.log"
    if ((Test-Path $logFile) -and (Get-Item $logFile).Length -gt 1000000) { Move-Item -Force $logFile "index\sync-pdfs.previous.log" }
}
function Say($text, $colour = "Gray") {
    if ($logFile) { Add-Content -Path $logFile -Value $text } else { Write-Host $text -ForegroundColor $colour }
}
function WriteList($path, $lines) {   # UTF-8 without BOM, LF endings: what tar -T and xargs on the VM expect
    [IO.File]::WriteAllText($path, (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding $false))
}

Say ("==== " + (Get-Date -Format "ddd dd MMM yyyy HH:mm:ss") + "  sync PDFs -> ${target}:~/$remoteDir")

foreach ($tool in "ssh", "scp", "tar") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { Say "$tool.exe was not found; it is part of Windows 10/11 (OpenSSH Client, tar)." "Red"; exit 1 }
}

# 1. What the VM has: relative path, size, modified time (whole seconds).
$listing = & ssh -o BatchMode=yes -o ConnectTimeout=15 $target "mkdir -p ~/$remoteDir && cd ~/$remoteDir && find . -type f -printf '%P\t%s\t%T@\n'" 2>$null
if ($LASTEXITCODE -ne 0) {
    Say "Could not reach ${target} (VPN off, or this machine's SSH key does not open the VM); nothing was copied." "Yellow"
    exit 3
}
$remote = @{}
foreach ($line in $listing) {
    if (-not $line) { continue }
    $p = $line -split "`t"
    if ($p.Count -lt 3) { continue }
    $remote[$p[0]] = @{ size = [int64]$p[1]; mtime = [int64][math]::Floor([double]$p[2]) }
}
Say ("VM holds {0:n0} files." -f $remote.Count)

# 2. What the collection has. One root goes straight into PDFs/; several go into PDFs/<folder name>/.
$cfg   = Get-Content "config\config.json" -Raw | ConvertFrom-Json
$roots = @($cfg.roots)
$epoch = [datetime]::new(1970, 1, 1, 0, 0, 0, [DateTimeKind]::Utc)   # a 'Z' literal would be shifted to local time
$local = @{}            # relative path on the VM -> @{ root; rel (Windows, relative to root); size; mtime }
foreach ($root in $roots) {
    $root = [Environment]::ExpandEnvironmentVariables($root) -replace '/', '\'
    if (-not (Test-Path -LiteralPath $root)) { Say "Skipping $root (not available on this machine)." "Yellow"; continue }
    $prefix = if ($roots.Count -eq 1) { "" } else { (Split-Path $root -Leaf) + "/" }
    Get-ChildItem -LiteralPath $root -Recurse -File -Filter *.pdf | ForEach-Object {
        $rel = $_.FullName.Substring($root.TrimEnd('\').Length).TrimStart('\')
        $key = $prefix + ($rel -replace '\\', '/')
        $local[$key] = @{ root = $root; rel = $rel; size = [int64]$_.Length
                          mtime = [int64][math]::Floor(($_.LastWriteTimeUtc - $epoch).TotalSeconds) }
    }
}
Say ("Collection holds {0:n0} files." -f $local.Count)
if ($local.Count -eq 0) { Say "No PDFs found locally; refusing to empty the VM's copy." "Yellow"; exit 2 }

# 3. Decide. A file is sent when the VM lacks it or its size or time (+/-2 s) differs; VM-only files are removed.
$toCopy = @(); foreach ($k in $local.Keys) {
    $r = $remote[$k]; $l = $local[$k]
    if (-not $r -or $r.size -ne $l.size -or [math]::Abs($r.mtime - $l.mtime) -gt 2) { $toCopy += $k }
}
$toDelete = @(); foreach ($k in $remote.Keys) { if (-not $local.ContainsKey($k)) { $toDelete += $k } }
if ($toDelete.Count -gt 20 -and $toDelete.Count -gt 0.05 * $remote.Count) {
    Say ("Refusing to delete {0:n0} of the VM's {1:n0} files in one run (more than 5%); if that is really intended, run again after checking the listing." -f $toDelete.Count, $remote.Count) "Red"
    $toDelete = @()
}
Say ("{0:n0} to copy, {1:n0} to delete." -f $toCopy.Count, $toDelete.Count)
foreach ($k in ($toCopy | Select-Object -First 3)) {   # why: shows the lookup when the decision looks wrong
    $r = $remote[$k]; $l = $local[$k]
    $why = if (-not $r) { "not on VM" } elseif ($r.size -ne $l.size) { "size $($r.size) vs $($l.size)" } else { "mtime $($r.mtime) vs $($l.mtime)" }
    Say ("  e.g. [{0}] {1}" -f $k, $why) "Cyan"
}

$tmp = Join-Path $env:TEMP "pdfsearch-sync"
if (-not (Test-Path $tmp)) { New-Item -ItemType Directory $tmp | Out-Null }
$failed = 0

# 4. Copy. Plain-ASCII names go as tar streams over ssh, per root (tar -C needs one base folder) in
#    batches so progress shows. Names with other characters go one by one with scp, because tar.exe
#    reads its list file in the Windows code page and cannot find such files (seen 8 Nov 2026).
function RemoteQuote($path) { '"' + ($path -replace '(["$`\\])', '\$1') + '"' }   # for the VM's shell
foreach ($root in ($toCopy | ForEach-Object { $local[$_].root } | Sort-Object -Unique)) {
    $all    = @($toCopy | Where-Object { $local[$_].root -eq $root } | Sort-Object)
    $keys   = @($all | Where-Object { $local[$_].rel -match '^[\x20-\x7E]+$' })
    $odd    = @($all | Where-Object { $local[$_].rel -notmatch '^[\x20-\x7E]+$' })
    $prefix = if ($roots.Count -eq 1) { "" } else { "/" + (Split-Path $root -Leaf) }
    $destRel = "$remoteDir$prefix"             # relative to the VM home folder
    $dest    = "`$HOME/$destRel"
    $done   = 0
    for ($i = 0; $i -lt $keys.Count; $i += $batchSize) {
        $batch = $keys[$i..([math]::Min($i + $batchSize, $keys.Count) - 1)]
        $list  = Join-Path $tmp "batch.txt"
        WriteList $list ($batch | ForEach-Object { $local[$_].rel -replace '\\', '/' })   # tar.exe takes forward slashes
        # cmd.exe pipes bytes faithfully; PowerShell 5.1 would turn the tar stream into text.
        $cmd = Join-Path $tmp "batch.cmd"
        $remoteCmd = "mkdir -p \`"$dest\`" && tar -xf - -C \`"$dest\`""
        Set-Content -Path $cmd -Encoding Ascii -Value "@tar -cf - -C `"$root`" -T `"$list`" | ssh $target `"$remoteCmd`""
        & cmd.exe /c $cmd 2>&1 | ForEach-Object { if ("$_" -notmatch '^\s*$') { Say "  $_" "DarkYellow" } }
        if ($LASTEXITCODE -ne 0) { $failed += $batch.Count; Say ("  batch of {0} reported an error (code {1})" -f $batch.Count, $LASTEXITCODE) "Red" }
        $done += $batch.Count
        Say ("  copied {0:n0} / {1:n0}  ({2})" -f $done, $all.Count, (Split-Path $root -Leaf))
    }
    if ($odd.Count -gt 0) {
        # Their folders first (one ssh), then the files (one scp each, times preserved with -p).
        $dirs = @($odd | ForEach-Object { $d = Split-Path ($local[$_].rel -replace '\\', '/') -Parent; if ($d) { "$destRel/" + ($d -replace '\\', '/') } else { $destRel } } | Sort-Object -Unique)
        & ssh $target ("mkdir -p " + (($dirs | ForEach-Object { '$HOME/' + (RemoteQuote $_) }) -join " ")) | Out-Null
        foreach ($k in $odd) {
            $src = Join-Path $root $local[$k].rel
            $rem = "~/$destRel/" + ($local[$k].rel -replace '\\', '/')   # scp resolves ~ itself (SFTP mode); no shell quoting
            & scp -q -p $src "${target}:$rem"
            if ($LASTEXITCODE -ne 0) { $failed++; Say "  could not copy $k" "Red" }
            $done++
        }
        Say ("  copied {0:n0} / {1:n0}  ({2}; {3} with non-ASCII names sent singly)" -f $done, $all.Count, (Split-Path $root -Leaf), $odd.Count)
    }
}

# 5. Delete on the VM what the collection no longer has, then drop emptied folders.
if ($toDelete.Count -gt 0) {
    $del = Join-Path $tmp "delete.txt"
    WriteList $del ($toDelete | Sort-Object)
    & scp -q $del "${target}:/tmp/pdfsearch-delete.txt"
    if ($LASTEXITCODE -eq 0) {
        & ssh $target "cd ~/$remoteDir && xargs -d '\n' rm -f -- < /tmp/pdfsearch-delete.txt; rm -f /tmp/pdfsearch-delete.txt; find . -mindepth 1 -type d -empty -delete"
        if ($LASTEXITCODE -ne 0) { Say "  deleting on the VM reported an error" "Red"; $failed++ }
        else { foreach ($k in $toDelete) { Say "  removed $k" } }
    } else { Say "  could not send the deletion list" "Red"; $failed++ }
}

if ($failed -gt 0) { Say "Finished with errors ($failed file(s) not confirmed); the next run retries them." "Red"; exit 1 }
Say ("Done: {0:n0} copied, {1:n0} removed; the VM now mirrors the collection." -f $toCopy.Count, $toDelete.Count) "Green"
exit 0
