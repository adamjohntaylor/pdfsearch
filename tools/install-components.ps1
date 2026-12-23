# install-components.ps1 - check for, and install, the open-source components PDFSearch runs on (1.13.0).
# Run by PDFSearch-SETUP.bat (which bypasses the execution policy for this script only); usable on its own:
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\install-components.ps1 -CheckOnly
#
# What it looks for, and what it does when one is missing:
#
#   Python 3.11 or later     needed    installed for this user only: with winget where Windows has it, otherwise
#                                      the installer from python.org, whose signature is checked first
#   the environment (.venv)  needed    made beside the program with "python -m venv"
#   Flask, PyMuPDF           needed    installed into .venv with pip from tools\PDFSearch-requirements.txt
#                                      (Werkzeug, Jinja2 and the rest of what Flask needs come with it)
#   Visual C++ runtime       needed    by PyMuPDF. Microsoft's, not open source; most computers have it. Where it is
#                                      missing (a new Windows; found in Windows Sandbox, 1.13.0) PyMuPDF does not
#                                      load: the msvc-runtime package is put into .venv with pip, and msvcp140.dll beside PyMuPDF.
#                                      Microsoft's own installer would need administrator rights
#   SQLite with FTS5         needed    part of Python: checked, never installed
#   PDF.js                   needed    part of PDFSearch (app\static\pdfjs): checked, never installed
#   Tesseract OCR            optional  for scanned PDFs: with winget, otherwise the installer from the Tesseract
#                                      project on GitHub, checked against the SHA-256 written below
#   Microsoft Edge           optional  not open source, and part of Windows: PDFSearch opens in a window of its
#                                      own with it, and in the browser without it. Checked, never installed
#
# Nothing here needs administrator rights. Nothing is installed with -CheckOnly.
#
#   -CheckOnly          report what is here and what is missing; change nothing
#   -Ocr ask|yes|no     Tesseract when it is missing: ask (the default), install it, or leave it
#   -NoWinget           do not use winget even where it is installed (to try the downloads)
#   -ResultFile FILE    write PY=<python.exe> and TESS=<Tesseract's folder> there, for PDFSearch-SETUP.bat
#
# Exit code: 0 = everything needed is here; 1 = something needed is missing or could not be installed.

param(
    [switch]$CheckOnly,
    [ValidateSet("ask", "yes", "no")][string]$Ocr = "ask",
    [switch]$NoWinget,
    [string]$ResultFile = ""
)

$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$Root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $Root

# ---- what is installed when winget is not there -----------------------------------------
# The newest Python 3.13 that python.org publishes a Windows installer for; its signature is checked.
$PythonVersion = "3.13.17"
$PythonUrl     = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-amd64.exe"
$PythonSigner  = "Python Software Foundation"
# Tesseract 5.5.0 as built by the University of Mannheim, from the Tesseract project's own releases.
$TesseractVersion = "5.5.0"
$TesseractUrl     = "https://github.com/tesseract-ocr/tesseract/releases/download/5.5.0/tesseract-ocr-w64-setup-5.5.0.20241111.exe"
$TesseractSha256  = "f3fc4236425b690c8be756f35793f77394ee004be0a6460a440c754d892f68bc"

$MinPython = [version]"3.11"
$Report = New-Object System.Collections.ArrayList
$Failed = $false

function Say([string]$text, [string]$colour = "") {
    if ($colour) { Write-Host $text -ForegroundColor $colour } else { Write-Host $text }
}

function Note([string]$name, [string]$state, [string]$detail, [bool]$needed) {
    [void]$Report.Add([pscustomobject]@{ Name = $name; State = $state; Detail = $detail; Needed = $needed })
    if ($needed -and $state -eq "MISSING") { $script:Failed = $true }
}

function Get-Winget {
    if ($NoWinget) { return $null }
    $c = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    return $null
}

function Get-Download([string]$url, [string]$name) {
    # The file, in a folder of its own under TEMP, or $null.
    $dir = Join-Path $env:TEMP ("pdfsearch-setup-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $file = Join-Path $dir $name
    try {
        Invoke-WebRequest -Uri $url -OutFile $file -UseBasicParsing -ErrorAction Stop
    } catch {
        Say ("  Could not download " + $url) "Yellow"
        Say ("  " + $_.Exception.Message) "Yellow"
        return $null
    }
    if (-not (Test-Path -LiteralPath $file)) { return $null }
    return $file
}

function Get-PythonVersion([string]$exe) {
    # The version of a python.exe as [version], or $null when it does not run.
    try {
        $out = & $exe -c "import sys; print('%d.%d.%d' % sys.version_info[:3])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) { return [version](($out | Select-Object -First 1).Trim()) }
    } catch { }
    return $null
}

function Find-Python {
    # The first Python of 3.11 or later: where the installers put it, then PATH (never the Microsoft Store's
    # stand-in under WindowsApps, which only opens the Store).
    $places = @()
    foreach ($v in "313", "314", "312", "311") {
        $places += (Join-Path $env:LOCALAPPDATA "Programs\Python\Python$v\python.exe")
    }
    foreach ($v in "313", "314", "312", "311") {
        if ($env:ProgramFiles) { $places += (Join-Path $env:ProgramFiles "Python$v\python.exe") }
    }
    foreach ($c in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
        if ($c.Source -and $c.Source -notlike "*\Microsoft\WindowsApps\*") { $places += $c.Source }
    }
    foreach ($p in $places) {
        if (Test-Path -LiteralPath $p) {
            $v = Get-PythonVersion $p
            if ($v -and $v -ge $MinPython) { return [pscustomobject]@{ Exe = $p; Version = $v } }
        }
    }
    return $null
}

function Install-Python {
    $winget = Get-Winget
    if ($winget) {
        Say "  Installing Python 3.13 with winget (for this user only) ..."
        & $winget install --id Python.Python.3.13 -e --accept-source-agreements --accept-package-agreements --override "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0" | Out-Host
        if (Find-Python) { return }
        Say "  winget did not install Python; trying python.org." "Yellow"
    }
    Say ("  Downloading Python " + $PythonVersion + " from python.org ...")
    $file = Get-Download $PythonUrl ("python-" + $PythonVersion + "-amd64.exe")
    if (-not $file) { return }
    $sig = Get-AuthenticodeSignature -LiteralPath $file
    if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notlike ("*" + $PythonSigner + "*")) {
        Say ("  The file downloaded is not signed by the " + $PythonSigner + " (" + $sig.Status + "). Not installed.") "Red"
        return
    }
    Say "  Installing Python (for this user only; a minute or two) ..."
    $p = Start-Process -FilePath $file -Wait -PassThru -ArgumentList "/quiet", "InstallAllUsers=0", "InstallLauncherAllUsers=0", "PrependPath=1", "Include_launcher=1", "Include_test=0"
    if ($p.ExitCode -ne 0) { Say ("  The Python installer ended with code " + $p.ExitCode + ".") "Yellow" }
    Remove-Item -LiteralPath (Split-Path $file) -Recurse -Force -ErrorAction SilentlyContinue
}

function Find-Tesseract {
    # The folder holding tesseract.exe, or $null. The same places app\indexer.py looks in.
    $folders = @()
    if ($env:ProgramFiles) { $folders += (Join-Path $env:ProgramFiles "Tesseract-OCR") }
    $folders += (Join-Path $env:LOCALAPPDATA "Programs\Tesseract-OCR")
    foreach ($f in $folders) {
        if (Test-Path -LiteralPath (Join-Path $f "tesseract.exe")) { return $f }
    }
    $c = Get-Command tesseract.exe -ErrorAction SilentlyContinue
    if ($c) { return (Split-Path $c.Source) }
    return $null
}

function Get-TesseractVersion([string]$folder) {
    try {
        $out = & (Join-Path $folder "tesseract.exe") --version 2>&1 | ForEach-Object { "$_" }
        $m = [regex]::Match(($out -join " "), "tesseract\s+v?([\w.\-]+)")
        if ($m.Success) { return $m.Groups[1].Value }
    } catch { }
    return ""
}

function Install-Tesseract {
    $winget = Get-Winget
    if ($winget) {
        Say "  Installing Tesseract OCR with winget ..."
        & $winget install --id UB-Mannheim.TesseractOCR -e --accept-source-agreements --accept-package-agreements | Out-Host
        if (Find-Tesseract) { return }
        Say "  winget did not install Tesseract; trying the Tesseract project's own installer." "Yellow"
    }
    Say ("  Downloading Tesseract OCR " + $TesseractVersion + " from github.com/tesseract-ocr ...")
    $file = Get-Download $TesseractUrl "tesseract-setup.exe"
    if (-not $file) { return }
    $hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower()
    if ($hash -ne $TesseractSha256) {
        Say "  The file downloaded is not the one PDFSearch expects (its SHA-256 differs). Not installed." "Red"
        return
    }
    Say "  Installing Tesseract OCR ..."
    $p = Start-Process -FilePath $file -Wait -PassThru -ArgumentList "/S"
    if ($p.ExitCode -ne 0) { Say ("  The Tesseract installer ended with code " + $p.ExitCode + ".") "Yellow" }
    Remove-Item -LiteralPath (Split-Path $file) -Recurse -Force -ErrorAction SilentlyContinue
}

function Test-Packages([string]$venvPython) {
    # Asks the environment's Python what it has. Returns a table: flask, pymupdf, sqlite, fts5, error.
    $code = @'
import sys
out = {}
try:
    from importlib.metadata import version
    import flask
    out["flask"] = version("flask")
except Exception as e:
    out["flask_error"] = "%s: %s" % (type(e).__name__, e)
try:
    from importlib.metadata import version
    import pymupdf
    pymupdf.open().new_page()
    out["pymupdf"] = version("pymupdf")
except Exception as e:
    out["pymupdf_error"] = "%s: %s" % (type(e).__name__, e)
try:
    from importlib.metadata import version
    out["msvc"] = version("msvc-runtime")
except Exception:
    pass
try:
    import sqlite3
    out["sqlite"] = sqlite3.sqlite_version
    c = sqlite3.connect(":memory:")
    c.execute("create virtual table t using fts5(x)")
    c.execute("create virtual table v using fts5vocab(t, 'instance')")
    out["fts5"] = "yes"
except Exception as e:
    out["sqlite_error"] = "%s: %s" % (type(e).__name__, e)
for k, v in out.items():
    print("%s=%s" % (k, str(v).replace("\n", " ")))
'@
    $file = Join-Path $env:TEMP ("pdfsearch-check-" + [guid]::NewGuid().ToString("N").Substring(0, 8) + ".py")
    [IO.File]::WriteAllText($file, $code, (New-Object Text.UTF8Encoding $false))
    $found = @{}
    try {
        $lines = & $venvPython -B $file 2>$null
        foreach ($line in @($lines)) {
            $i = "$line".IndexOf("=")
            if ($i -gt 0) { $found["$line".Substring(0, $i)] = "$line".Substring($i + 1) }
        }
    } catch { }
    Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
    return $found
}

Say ""
if ($CheckOnly) { Say " Checking the components PDFSearch needs (nothing will be installed) ..." "Cyan" }
else            { Say " Checking the components PDFSearch needs, and installing what is missing ..." "Cyan" }
Say ""

# ---- 1. Python ------------------------------------------------------------------------
$py = Find-Python
$pyState = "found"
if (-not $py -and -not $CheckOnly) {
    Say " Python was not found."
    Install-Python
    $py = Find-Python
    $pyState = "installed now"
}
if ($py) { Note "Python" $pyState ("" + $py.Version + "   " + $py.Exe) $true }
else     { Note "Python" "MISSING" "3.11 or later; https://www.python.org/downloads/windows/" $true }

# ---- 2. the environment, and 3. the packages ---------------------------------------------
$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
$venvState = "found"
if ((Test-Path -LiteralPath $venvPython) -and -not (Get-PythonVersion $venvPython)) {
    # Copied from another computer, or its Python has gone: it cannot be mended, only made again.
    if (-not $CheckOnly) {
        Say " The Python environment here does not run (copied from another computer?). Making it again."
        Remove-Item -LiteralPath (Join-Path $Root ".venv") -Recurse -Force -ErrorAction SilentlyContinue
    }
}
if (-not (Test-Path -LiteralPath $venvPython) -and $py -and -not $CheckOnly) {
    Say " Making the Python environment (.venv) ..."
    & $py.Exe -m venv (Join-Path $Root ".venv") 2>&1 | ForEach-Object { Say ("  " + $_) }
    $venvState = "made now"
}
$venvRuns = (Test-Path -LiteralPath $venvPython) -and [bool](Get-PythonVersion $venvPython)
if ($venvRuns) { Note "The environment" $venvState ".venv, beside the program" $true }
else           { Note "The environment" "MISSING" ".venv, made by PDFSearch-SETUP.bat" $true }

$have = @{}
$packState = "found"
if ($venvRuns) {
    $have = Test-Packages $venvPython
    if ((-not $have["flask"] -or -not $have["pymupdf"]) -and -not $CheckOnly) {
        Say " Installing Flask and PyMuPDF into the environment (a minute or two) ..."
        & $venvPython -m pip install --quiet --disable-pip-version-check --upgrade pip 2>&1 | ForEach-Object { Say ("  " + $_) }
        & $venvPython -m pip install --quiet --disable-pip-version-check -r (Join-Path $Root "tools\PDFSearch-requirements.txt") 2>&1 | ForEach-Object { Say ("  " + $_) }
        if ($LASTEXITCODE -ne 0) { Say "  pip could not install the packages. Is this computer on the internet?" "Yellow" }
        $have = Test-Packages $venvPython
        $packState = "installed now"
    }
}
# PyMuPDF is there but does not load: the computer has no Visual C++ runtime. Put one into the environment.
$runtimeState = "found"
$noRuntime = { $venvRuns -and -not $have["pymupdf"] -and ("" + $have["pymupdf_error"]) -match "DLL load failed" }
if ((& $noRuntime) -and -not $CheckOnly) {
    Say " PyMuPDF needs Microsoft's Visual C++ runtime, which this computer does not have."
    Say " Installing it into the environment (no administrator rights needed) ..."
    & $venvPython -m pip install --quiet --disable-pip-version-check msvc-runtime 2>&1 | ForEach-Object { Say ("  " + $_) }
    # The package puts the DLLs in .venv and .venv\Scripts. Windows looks for what a module needs beside the module
    # and beside the program that is running, and in an environment that program is the Python the environment was
    # made from, not .venv\Scripts\python.exe. So msvcp140.dll, the one PyMuPDF asks for and Python does not bring,
    # is copied to where PyMuPDF is.
    $beside = Join-Path $Root ".venv\Lib\site-packages\pymupdf"
    if (Test-Path -LiteralPath $beside) {
        Get-ChildItem -LiteralPath (Join-Path $Root ".venv\Scripts") -Filter "msvcp140*.dll" -ErrorAction SilentlyContinue |
            Copy-Item -Destination $beside -Force -ErrorAction SilentlyContinue
    }
    $have = Test-Packages $venvPython
    $runtimeState = "installed now"
}
if ($have["flask"]) { Note "Flask" $packState $have["flask"] $true }
else { Note "Flask" "MISSING" ("" + $have["flask_error"]) $true }
if ($have["pymupdf"]) { Note "PyMuPDF" $packState $have["pymupdf"] $true }
else { Note "PyMuPDF" "MISSING" ("" + $have["pymupdf_error"]) $true }
if ($have["pymupdf"] -and $have["msvc"]) { Note "Visual C++ runtime" $runtimeState ($have["msvc"] + "   in .venv (msvc-runtime), for PyMuPDF") $true }
elseif ($have["pymupdf"]) { Note "Visual C++ runtime" "found" "part of this Windows, for PyMuPDF" $true }
elseif (& $noRuntime) { Note "Visual C++ runtime" "MISSING" "PyMuPDF cannot load without it; PDFSearch-SETUP.bat installs it" $true }

# ---- 4. SQLite with FTS5 (part of Python) ---------------------------------------------
if ($have["fts5"]) { Note "SQLite with FTS5" "found" ($have["sqlite"] + "   part of Python") $true }
elseif ($venvRuns) { Note "SQLite with FTS5" "MISSING" ("this Python's SQLite has no FTS5. " + $have["sqlite_error"]) $true }
else { Note "SQLite with FTS5" "MISSING" "part of Python; not checked without the environment" $true }

# ---- 5. PDF.js (part of PDFSearch) ------------------------------------------------------
$pdfjs = Join-Path $Root "app\static\pdfjs"
if ((Test-Path -LiteralPath (Join-Path $pdfjs "web\viewer.html")) -and (Test-Path -LiteralPath (Join-Path $pdfjs "build\pdf.mjs"))) {
    Note "PDF.js" "found" "app\static\pdfjs   part of PDFSearch" $true
} else {
    Note "PDF.js" "MISSING" "app\static\pdfjs is incomplete: unzip the release again" $true
}

# ---- 6. Tesseract OCR (optional) ------------------------------------------------------
$tess = Find-Tesseract
$tessState = "found"
if (-not $tess -and -not $CheckOnly) {
    $want = $Ocr
    if ($want -eq "ask") {
        Say ""
        Say " Tesseract OCR lets PDFSearch read scanned PDFs that have no text layer."
        $answer = Read-Host " Install Tesseract OCR now? [Y/N]"
        if ($answer -match "^\s*y") { $want = "yes" } else { $want = "no" }
    }
    if ($want -eq "yes") {
        Install-Tesseract
        $tess = Find-Tesseract
        $tessState = "installed now"
    }
}
if ($tess) {
    $langs = @(Get-ChildItem -LiteralPath (Join-Path $tess "tessdata") -Filter "*.traineddata" -ErrorAction SilentlyContinue | ForEach-Object { $_.BaseName } | Where-Object { $_ -ne "osd" })
    $tv = Get-TesseractVersion $tess
    if ($tv -and $langs.Count -gt 0) { Note "Tesseract OCR" $tessState ($tv + "   " + $tess + "   languages: " + ($langs -join ", ")) $false }
    elseif ($tv) { Note "Tesseract OCR" "INCOMPLETE" ($tv + "   " + $tess + "   no language files in tessdata") $false }
    else { Note "Tesseract OCR" "INCOMPLETE" ($tess + "   tesseract.exe does not run") $false; $tess = $null }
} else {
    Note "Tesseract OCR" "not installed" "optional: scanned PDFs are listed under Issues until it is" $false
}

# ---- 7. Microsoft Edge (optional; part of Windows) -------------------------------------
$edge = $null
foreach ($hive in "HKCU:", "HKLM:") {
    try {
        $v = (Get-ItemProperty -Path ($hive + "\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe") -ErrorAction Stop)."(default)"
        if ($v -and (Test-Path -LiteralPath $v)) { $edge = $v; break }
    } catch { }
}
if (-not $edge) {
    foreach ($base in ${env:ProgramFiles(x86)}, $env:ProgramFiles, $env:LOCALAPPDATA) {
        if ($base -and (Test-Path -LiteralPath (Join-Path $base "Microsoft\Edge\Application\msedge.exe"))) {
            $edge = Join-Path $base "Microsoft\Edge\Application\msedge.exe"; break
        }
    }
}
if ($edge) { Note "Microsoft Edge" "found" "for PDFSearch's own window" $false }
else { Note "Microsoft Edge" "not installed" "optional: PDFSearch opens in the browser instead" $false }

# ---- the report ---------------------------------------------------------------------------
Say ""
Say " Component           State          Detail" "Cyan"
Say " ------------------  -------------  ----------------------------------------------" "Cyan"
foreach ($r in $Report) {
    $colour = "Green"
    if ($r.State -eq "MISSING") { $colour = "Red" }
    elseif ($r.State -eq "not installed" -or $r.State -eq "INCOMPLETE") { $colour = "Yellow" }
    Say (" " + $r.Name.PadRight(18) + "  " + $r.State.PadRight(13) + "  " + $r.Detail) $colour
}
Say ""
if ($Failed) {
    if ($CheckOnly) { Say " Something PDFSearch needs is missing. Run PDFSearch-SETUP.bat to install it." "Yellow" }
    else { Say " Something PDFSearch needs could not be installed (see above)." "Red" }
} else {
    Say " Everything PDFSearch needs is here." "Green"
}

if ($ResultFile) {
    $lines = @()
    if ($py) { $lines += ("PY=" + $py.Exe) }
    if ($tess) { $lines += ("TESS=" + $tess) }
    [IO.File]::WriteAllLines($ResultFile, [string[]]$lines, (New-Object Text.UTF8Encoding $false))
}
if ($Failed) { exit 1 }
exit 0
