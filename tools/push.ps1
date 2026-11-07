# push.ps1 - commit any local changes to PDFSearch and push them to GitHub.
# Run via PDFSearch-push.bat in the program folder (it bypasses the execution policy for this script only).
# Authentication comes from Git Credential Manager (the same login the
# Sydney dashboard uses), so no token is needed here.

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
    $default = "Update " + (Get-Date -Format "yyyy-MM-dd HH:mm")
    $msg = Read-Host "Commit message [$default]"
    if ([string]::IsNullOrWhiteSpace($msg)) { $msg = $default }
    git add -A
    git commit -q -m $msg
    Write-Host ("Committed: " + $msg) -ForegroundColor Green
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
    git push
    if ($LASTEXITCODE -ne 0) { throw "git push failed (exit code $LASTEXITCODE)" }
    Write-Host ""
    Write-Host "Pushed." -ForegroundColor Green
}

Write-Host ""
Read-Host "Press Enter to close"
