# push.ps1 - commit any local changes to PDFSearch and push them to GitHub.
# Run via PDFSearch-PUSH.bat in the program folder (it bypasses the execution policy for this script only).
# Authentication comes from Git Credential Manager (the same login the
# Sydney dashboard uses), so no token is needed here.
# Since 1.11.0 this is the exception, not the routine: Claude sessions push from their own clone and
# the computers only run PDFSearch-UPDATE.bat. Use this for a change made by hand on this computer.

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")

$host.UI.RawUI.WindowTitle = "PDFSearch - push to GitHub"
Write-Host ""
Write-Host "PDFSearch - push to GitHub" -ForegroundColor Cyan
Write-Host ("Repository: " + (git remote get-url origin))
Write-Host ("Branch:     " + (git rev-parse --abbrev-ref HEAD))
Write-Host ""

# 1. Anything uncommitted?
$changes = git status --porcelain
if ($changes) {
    Write-Host "Uncommitted changes:" -ForegroundColor Yellow
    git status --short
    Write-Host ""
    # The commit message is led by the version number from app\version.py: "v1.1.2" on its own if
    # Enter is pressed, or "v1.1.2: <what you type>". A warning appears if the number has not changed
    # since the last commit, since every pushed change is meant to bump it (see docs\CHANGELOG.md).
    $version = $null
    if (Test-Path "app\version.py") {
        $m = [regex]::Match((Get-Content "app\version.py" -Raw), '__version__\s*=\s*"([^"]+)"')
        if ($m.Success) { $version = $m.Groups[1].Value }
    }
    if ($version) {
        # The file is absent from HEAD the first time it is committed; git's "fatal: path ... not in
        # 'HEAD'" must not stop the script, so the error preference is relaxed for this one call.
        $committed = $null
        $prevEap = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $committed = & git show "HEAD:app/version.py" 2>$null
            if ($LASTEXITCODE -ne 0) { $committed = $null }
        } catch { $committed = $null } finally { $ErrorActionPreference = $prevEap }
        if ($committed -and ($committed -join "`n") -match ('__version__\s*=\s*"' + [regex]::Escape($version) + '"')) {
            Write-Host ("Note: app\version.py still says " + $version + " - the last commit had the same number.") -ForegroundColor Yellow
        }
        $default = "v" + $version
        $msg = Read-Host "Commit message [$default] (type a note to append after the version)"
        if ([string]::IsNullOrWhiteSpace($msg)) { $msg = $default } else { $msg = $default + ": " + $msg.Trim() }
    } else {
        $default = "Update " + (Get-Date -Format "yyyy-MM-dd HH:mm")
        $msg = Read-Host "Commit message [$default]"
        if ([string]::IsNullOrWhiteSpace($msg)) { $msg = $default }
    }
    git add -A
    git commit -q -m $msg
    Write-Host ("Committed: " + $msg) -ForegroundColor Green
    # Tag the commit with the version so GitHub lists it under Tags; an existing tag is left alone.
    if ($version -and -not (git tag -l ("v" + $version))) {
        git tag -a ("v" + $version) -m ("PDFSearch " + $version)
        Write-Host ("Tagged:    v" + $version) -ForegroundColor Green
    }
} else {
    Write-Host "Working tree clean - nothing new to commit."
}

# 2. Anything to push?
git fetch -q origin
$ahead = [int](git rev-list --count '@{u}..HEAD')
if ($ahead -eq 0) {
    Write-Host "GitHub is already up to date." -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host ("Pushing " + $ahead + " commit(s)...") -ForegroundColor Cyan
    git log --oneline '@{u}..HEAD'
    git push --follow-tags
    if ($LASTEXITCODE -ne 0) { throw "git push failed (exit code $LASTEXITCODE)" }
    Write-Host ""
    Write-Host "Pushed." -ForegroundColor Green
}

Write-Host ""
Read-Host "Press Enter to close"
