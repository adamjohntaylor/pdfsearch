# pull.ps1 - fetch the latest PDFSearch commits from GitHub and apply them here.
# Run via PDFSearch-UPDATE.bat in the program folder (it bypasses the execution policy for this script only).
# Use this on the machine you did NOT commit from (e.g. on Hannah after committing on the uni laptop).
# Authentication comes from Git Credential Manager, so no token is needed here.

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")

$host.UI.RawUI.WindowTitle = "PDFSearch - update from GitHub"
Write-Host ""
Write-Host "PDFSearch - update from GitHub" -ForegroundColor Cyan
Write-Host ("Repository: " + (git remote get-url origin))
Write-Host ("Branch:     " + (git rev-parse --abbrev-ref HEAD))
Write-Host ""

# 1. Refuse to pull over uncommitted local edits (run PDFSearch-PUSH.bat first, or discard them).
$changes = git status --porcelain --untracked-files=no
if ($changes) {
    Write-Host "You have uncommitted local changes:" -ForegroundColor Yellow
    git status --short
    Write-Host ""
    Write-Host "Commit and push them first (PDFSearch-PUSH.bat), or discard them, then run PDFSearch-UPDATE.bat again." -ForegroundColor Yellow
    Read-Host "Press Enter to close"
    exit 1
}

# 2. What is new on GitHub?
git fetch -q origin
if ($LASTEXITCODE -ne 0) { throw "git fetch failed (exit code $LASTEXITCODE)" }
$behind = [int](git rev-list --count 'HEAD..@{u}')
$ahead  = [int](git rev-list --count '@{u}..HEAD')

if ($behind -eq 0) {
    Write-Host "Already up to date with GitHub." -ForegroundColor Green
} else {
    Write-Host ("Pulling " + $behind + " new commit(s):") -ForegroundColor Cyan
    git log --oneline 'HEAD..@{u}'
    Write-Host ""
    $reqBefore = (git ls-tree HEAD tools/PDFSearch-requirements.txt) -join ''
    if ($ahead -gt 0) {
        Write-Host "This copy also has $ahead unpushed commit(s); rebasing them on top." -ForegroundColor Yellow
        git pull --rebase
    } else {
        git pull --ff-only
    }
    if ($LASTEXITCODE -ne 0) { throw "git pull failed (exit code $LASTEXITCODE) - resolve the conflict and try again" }
    Write-Host ""
    Write-Host "Updated." -ForegroundColor Green
    $reqAfter = (git ls-tree HEAD tools/PDFSearch-requirements.txt) -join ''
    if ($reqBefore -ne $reqAfter) {
        Write-Host "tools\PDFSearch-requirements.txt changed - run PDFSearch-SETUP.bat to update the .venv." -ForegroundColor Yellow
    }
}

Write-Host ""
Read-Host "Press Enter to close"
