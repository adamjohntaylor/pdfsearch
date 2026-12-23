# Making a release of PDFSearch

A release is the copy for people who use PDFSearch: a zip with what is needed to set it up and run it, and none of the
development files. The repository keeps everything.

## What is in it

`tools/make_release.py` builds it from a list of what goes **in** (`FOLDERS` and `FILES` at its top). A file added to the
repository later stays out until it is added to that list on purpose.

- **In:** `app/`, `images/`, `mac/`, `PDFSearch-RUN.bat`, `PDFSearch-SETUP.bat`, `LICENSE`, `config/config.example.json`; in `docs/` the
  README, the installation note, the changelog, the how-tos and the licences; in `tools/` the scripts Setup, the start and the
  automatic updates use, and `diagnose-issues.py`.
- **Out:** `CLAUDE.md`, `CLAUDE-log.md`, `tests/`, `server/`, `.github/`, git's own files; `PDFSearch-PUSH.bat`,
  `-UPDATE.bat`, `-CLONE.cmd`, `-DEPLOY.bat`; the test and one-off tools and the mirror to the VM; `docs/DESIGN.md`,
  `docs/FILES.md` and this note.
- **The build stops** if the list would take in a PDF, an index, a log or somebody's `config.json`.

## How one is made

Push a new number in `app/version.py` to `main`, with its entry in `docs/CHANGELOG.md`. GitHub then runs
`.github/workflows/release.yml` (the *Actions* tab shows it). On a Windows machine: the tests, then `PDFSearch-RUN.bat`, its window, a second start, and
closing it. Then the build, and a trial of the zip: unzipped
elsewhere, started with no settings, given a folder, an invented paper indexed and found. If all of that passes, it publishes
*PDFSearch \<version\>* on the *Releases* page with the zip, and makes the tag `v<version>` itself. A version that has a
release is left alone. *Run workflow* on the *Actions* tab does the same on request.

The repository is private, so its releases are too. To give PDFSearch to somebody, download the zip and send it.

On a computer: `python -B tools/make_release.py --check` builds `dist/` (kept out of git) and tries it.

## Trying Setup on a clean Windows

GitHub's machine has Python and Microsoft's runtime already, so it cannot show what a new computer meets. On a Windows
computer with the Windows Sandbox feature (the University laptop has it):

    powershell -NoProfile -ExecutionPolicy Bypass -File tests\sandbox\Start-Trial.ps1

It builds the zip and starts a sandbox that has no Python, no Tesseract, no winget and no Visual C++ runtime. There
`PDFSearch-SETUP.bat` is run without questions, as a standard user and then as an administrator; invented PDFs are
indexed with OCR; PDFSearch is started as the shortcut starts it and asked for a page of text and a scanned page.
About five minutes. Do this after any change to Setup, `tools\install-components.ps1` or the requirements.
Not tried by it: installing with winget (the sandbox has none), and the questions Setup asks.

## Bringing an installed release up to date

Close PDFSearch, and unzip the new release over the same folder. The settings (`config\config.json`), the index and the Python
environment are not in the zip and are kept. Do not run Setup again: it begins afresh and deletes the index.
