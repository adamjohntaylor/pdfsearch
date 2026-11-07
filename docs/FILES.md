# PDFSearch — file inventory

Every file in the program folder, what it does, and where it lives. Kept
alongside `CLAUDE.md`, which refers here rather than repeating the list.
Last revised 8 November 2026 (1.3.2).

## Where the program lives

| Machine | Program folder | Collection indexed | Index |
|---|---|---|---|
| Hannah (Adam's PC) | `D:\Users\adam\Utilities\pdfSearch` | `O:\Nota Bene\PDFs` (OneDrive) | `index\index.db` |
| University laptop (managed; standard user) | `C:\Users\attaylo\Utilities\PDFSearch` (installed 7 Nov 2026 via `PDFSearch-CLONE.cmd` + `PDFSearch-SETUP.bat`) | `V:\PDFs` | `index\index.db` |
| Josh's Mac | *(planned, Christmas 2026; by hand, per `mac\README-MAC.md`)* | his own collection | likewise |

The program folder is deliberately **not** inside OneDrive: the Python
environment and the 1.7 GB index would otherwise be synced.

Source of record: `https://github.com/adamjohntaylor/pdfsearch` (private,
branch `main`). Everything below is in the repository except the rows marked
*local*, which `.gitignore` keeps out.

## Layout at a glance

```
pdfSearch\
  PDFSearch-RUN.bat            start the server          (desktop shortcut target)
  PDFSearch-SETUP.bat          one-click install on a new PC
  PDFSearch-PUSH.bat           commit + push to GitHub
  PDFSearch-UPDATE.bat         fetch + apply the latest commits from GitHub
  PDFSearch-CLONE.cmd          one-file bootstrap for a colleague (clone, then offer setup)
  CLAUDE.md                    guidance for Claude (project knowledge)
  config\                      config.json (local) and config.example.json
  index\                       index.db (+ -wal, -shm), index.lock while indexing, auto-index.log (local)
  .gitignore, .gitattributes   git housekeeping
  app\                         the program
  tools\                       helper scripts and the Python requirements
  docs\                        README, notes, licences, this inventory
  mac\                         macOS / Linux launcher and notes (the root is Windows-only)
  .venv\                       private Python environment       (local)
  .git\  .claude\              repository metadata; Claude Code settings (local)
```

## Root

| File | What it does |
|---|---|
| `PDFSearch-RUN.bat` | Starts the server. Sets up the purple "PDF SEARCH SERVER" console (100×37, 3000-line scroll-back), finds Python 3 without relying on PATH, creates `.venv` and installs the requirements on first run, then runs `app\app.py`. The desktop shortcut `PDFSearch.lnk` points here. |
| `PDFSearch-CLONE.cmd` | The one file to give a colleague. Opens a non-elevated PowerShell window, clones the repository into `%USERPROFILE%\Utilities\PDFSearch` (or `git pull`s an existing checkout), then offers to run `PDFSearch-SETUP.bat`. Needs Git for Windows; the private repository prompts for a GitHub sign-in on first use. |
| `PDFSearch-SETUP.bat` | One-click installation on a new PC, needing no administrator rights: installs Python 3.13 per-user via winget if absent, discards any copied `.venv`/`index\` (after confirmation), builds the environment, asks for the PDF folder and the index folder (refusing OneDrive/Google Drive/Dropbox/iCloud), offers Tesseract OCR via winget, writes `config\config.json`, creates the desktop shortcut (wherever Windows says the desktop is, OneDrive-redirected or not), calls `tools\install-auto-update-task.bat /quiet` for the update jobs and starts the server. |
| `PDFSearch-PUSH.bat` | Commits and pushes to GitHub. Runs `tools\push.ps1` with the execution policy bypassed for that script only. Authentication is Git Credential Manager's stored GitHub login, so it must be run from Windows (Claude's shell on Hannah can commit but not push). |
| `PDFSearch-UPDATE.bat` | The other direction: fetches and applies the latest commits from GitHub on the machine that did *not* commit them. Runs `tools\pull.ps1`, same execution-policy arrangement. |
| `CLAUDE.md` | Guidance for Claude: what the program is, conventions, state of play. A copy is the project knowledge of the "PDFSearch Server" Claude project. |
| `config\config.json` *(local)* | This machine's settings: `roots` (folders to index), `db` (index path, relative to the program folder), `ocr`, `ocr_language`, `tesseract`, `open_command`, `port` (5055), `extensions`. Written by setup (which creates the folder); machine-specific, so not in the repository. A relative `db` is resolved against the program root, not `config\`; the default is `"db": "index/index.db"`. |
| `config\config.example.json` | Template showing every key, with placeholder paths. |
| `index\index.db`, `index.db-wal`, `index.db-shm` *(local)* | The SQLite/FTS5 index and its write-ahead-log files, in their own folder. Delete all three to rebuild from nothing (or use the Rebuild button). `indexer.py` creates the folder if it is missing. |
| `index\auto-index.log` *(local)* | Appended to by every unattended update (`tools\auto-index.bat`). Kept with the index so the root holds only hand-launched files. Once it passes about 1 MB the batch file renames it to `auto-index.previous.log` (replacing the last one) and starts afresh. |
| `index\index.lock` *(local, transient)* | Exists only while an index run is in progress; holds the pid, start time and whether the web server or the command line started it. Stops the Task Scheduler job and the web server's Update button indexing at the same time (the second reports "another index run is in progress"). A lock whose pid is no longer running (the server window closed mid-run, a crash, a reboot) is taken over at once, as is an unreadable lock older than six hours. Delete it by hand only if a run has plainly died. |
| `.gitignore` | Keeps `.venv`, `__pycache__`, `index\`, logs, `config\config.json`, `.claude\` and `transcribed\` (finished copies of collection PDFs with embedded transcriptions, awaiting copying into the collection) out of the repository. |
| `.gitattributes` | Line-ending rules: `.bat`, `.ps1` and `.txt` are CRLF on checkout; `.py`, `.html`, `.md`, `.json`, `.sh` are LF. |

## `app\` — the program

| File | What it does |
|---|---|
| `app.py` | The Flask web application. Routes: `/` search page; `/view/<doc>/<page>` opens the PDF.js viewer at a page with the terms highlighted; `/pdf/…` serves the file; `/page/<id>` shows the indexed text of a page with matches marked; `/export.csv`; `/issues` and `/issues.csv` (extraction problems); `/open/<doc>` and `/reveal/<doc>` (open in the PDF app / show in folder); `/reindex` (POST, runs the indexer in a background thread); `/status` (JSON progress, polled by the page); `/help`. Resolves `config\config.json` through `indexer.py`; template auto-reload is on. |
| `indexer.py` | Builds and updates the index. Walks `roots`, extracts page text with PyMuPDF; when `ocr` is on, Tesseract reads pages that have no text layer, image pages carrying only a residual line (a copyright stamp on a scan), and pages whose text extracts as symbols (fonts without a Unicode mapping), rendered to a fixed pixel size so tiny ClearScan pages work. Stores `docs`, `pages`, two FTS5 tables (`fts_stem` with Porter stemming, `fts_exact`), fts5vocab tables for token positions, `issues` and `meta`. Incremental by file size and mtime; an OCR run revisits files flagged scanned/partial/symbols. `diagnose()` classifies each file's pages (blank by design, needs OCR, symbols, OCR'd and still empty) into the Issues types. The year is the four-digit year in the file name. Reads `config\config.json` from the program folder (the parent of `app\`) and resolves a relative `db` against it. Runnable directly (`--rebuild`, `--ocr`). |
| `query.py` | Query-language parser → AST → FTS5 expression. Implicit/explicit AND, OR, binary NOT, phrases, prefix `*`, `w/N` (unordered proximity → FTS5 NEAR), `pre/N` (ordered), chains, `(a OR b)` groups as proximity operands. Precedence: proximity > NOT > AND > OR. |
| `version.py` | The version number, `__version__ = "1.3.2"` (MAJOR.MINOR.PATCH, meaning in the file's docstring). The only place it is written; `app.py` imports it for the page header, the footer, the console banner and `/status`. Bump it with every pushed change and add a line to `docs\CHANGELOG.md`. |
| `search.py` | Runs a parsed query: FTS lookup, exact evaluation of `pre/N` from token positions, grouping of page hits by document (BM25), snippets, filters (folder, filename, year range), stemming/exact mode. |
| `templates\base.html` | Shared layout and styles: header ("By ajt", Issues and Help links), dialog behaviour, the resizable bottom viewer pane. |
| `templates\index.html` | The search page: query box with syntax popup, filter row, result cards, CSV export, footer with paths and the three index buttons (Update, Update with OCR, Rebuild from scratch) and their progress popups. |
| `templates\help.html` | The full user guide served at `/help`, with "try" examples for each operator. |
| `templates\issues.html` | Extraction-problems page: files grouped by cause, red = nothing indexed, amber = partly; open/folder buttons; CSV export. |
| `templates\page.html` | A single page's indexed text with the query terms marked. |
| `static\icon.svg` | The favicon. |
| `static\pdfjs\` | Mozilla PDF.js 5.4 prebuilt viewer (`build\`, `web\`, `LICENSE`), opened as `web\viewer.html?file=…#page=N&search=terms`. Third-party; do not edit. |

## `tools\` — helper scripts

| File | What it does |
|---|---|
| `index.bat` | Command-line indexing from the program folder: `index.bat` (incremental), `index.bat --rebuild`, `index.bat --ocr`. Creates `.venv` if missing. |
| `auto-index.bat` | Unattended incremental update, run by Task Scheduler or the Startup-folder shortcut; appends to `index\auto-index.log` (creating `index\` if needed, rotating the log at about 1 MB). Exits silently if `.venv` is absent. |
| `make-test-pdfs.py` | Writes nine small synthetic PDFs (named `firstauthorYEAR`, one encrypted, one containing `p < 0.05`, two image-only "scans" with a residual text line — one on ClearScan-sized 90×130 pt pages — and one with blank pages) to a folder (default `%TEMP%\pdfsearch-test\pdfs`) for testing indexing and query changes without touching the real collection. Run with `.venv\Scripts\python.exe`. |
| `test_pdfsearch.py` | The tests: the query parser (expected FTS5 expression and error message for each case) and an end-to-end run that indexes the synthetic PDFs in a temporary folder and checks proximity, ordering, filters, sorting, HTML escaping of snippets, the Issues classification of scans and blank pages, an OCR run over the scans (when Tesseract is found, on the PATH or via `config\config.json`), the missing-root guard and the lock; plus unit cases for `text_quality_issue()` and `diagnose()`. `.venv\Scripts\python.exe tools\test_pdfsearch.py` (or `-m pytest tools`). Add a case whenever the query language changes. |
| `diagnose-issues.py` | Looks closely at the files on the Issues page (or at the files/folders given): structure check and font kinds with whether they carry ToUnicode maps (both through `pikepdf`, if it has been installed by hand into the `.venv`; otherwise those two lines say so), encryption, producer/creator, page counts by class, a sample of the bad text and a trial OCR of one bad page at the indexer's render size, with a verdict per file; `--out file.csv` writes the findings. Read-only. |
| `install-auto-update-task.bat` | Registers (or replaces) the jobs that run `auto-index.bat`: "PDFSearch update 2-hourly" (from 08:00, interactive; a plain `schtasks` job that standard users may create) and "PDFSearch update at logon" (5 minutes after logon), the latter tried three ways because a managed PC refuses `schtasks /SC ONLOGON` to a standard user: `schtasks`, then `Register-ScheduledTask -AtLogOn` scoped to the user, then a shortcut `PDFSearch update at logon.lnk` in the user's Startup folder (`cmd /c timeout 300 & auto-index.bat`, minimised). Prints which route it used; `/quiet` suppresses the pause (used by setup); exit code 0/1/2 = both / 2-hourly only / neither. Run once per machine, and again if the program folder moves. Removal commands are in its header. |
| `PDFSearch-requirements.txt` | The packages pip installs into `.venv` (Flask, PyMuPDF, …). Referenced by the run, setup and index scripts as `tools\PDFSearch-requirements.txt`. |
| `pull.ps1` | The PowerShell behind `PDFSearch-UPDATE.bat`: works in the program folder, refuses to run over uncommitted local edits (push or discard them first), fetches, reports the incoming commits, then `git pull --ff-only` (or `--rebase` if this copy also has unpushed commits), warns when `tools\PDFSearch-requirements.txt` changed so the `.venv` can be refreshed with `PDFSearch-SETUP.bat`, and waits for Enter. |
| `push.ps1` | The PowerShell behind `PDFSearch-PUSH.bat`: works in the program folder, lists uncommitted changes and asks for a commit message, which is led by the version from `app\version.py` — Enter gives `v1.1.2`, typing a note gives `v1.1.2: note` (it warns if the number is the same as in the last commit). Commits, tags the commit `v1.1.2` if no such tag exists, fetches, pushes commits and tags (`--follow-tags`), and waits for Enter so the result can be read. Falls back to a timestamped message if `version.py` is missing. |

## `docs\` — notes and licences

| File | What it does |
|---|---|
| `FILES.md` | This inventory. |
| `CHANGELOG.md` | What changed in each version, newest first, with the version-number rules. Started at 1.1.2 (8 Nov 2026). |
| `PDFSearch-README.md` | User documentation: installation, query syntax, OCR, limitations, acknowledgements. (GitHub shows only a file named exactly `README.md` on the repository front page, so this one is read from the file list.) |
| `INSTALL-ON-A-NEW-PC.txt` | Plain-language steps for installing on another computer with `PDFSearch-SETUP.bat`. |
| `THIRD-PARTY-LICENCES.txt` | Licence texts for the bundled components: Flask, PyMuPDF (AGPL v3), SQLite, PDF.js (Apache 2.0), Tesseract (Apache 2.0); the summary table also names pikepdf (MPL 2.0, carrying qpdf, Apache 2.0), which `tools\diagnose-issues.py` uses only if installed by hand. Linked from Help > Acknowledgements. |

## `mac\` — macOS / Linux

The root is deliberately Windows-only; anything for a Mac lives here. The
Python program needs no changes (`app.py` opens and reveals files through
`open_in_default_app` / `reveal_in_file_manager`, which branch on
`sys.platform`). The port is **on hold** beyond these basics (Nov 2026).

| File | What it does |
|---|---|
| `PDFSearch-RUN.sh` | Starts the server from a Terminal: `cd`s to the program folder (its parent), needs `python3` on PATH, creates `.venv` and installs `tools\PDFSearch-requirements.txt` on first run, then runs `app/app.py`. Counterpart of `PDFSearch-RUN.bat` without the console cosmetics. LF line endings, executable bit set. |
| `README-MAC.md` | Hand-installation steps for a Mac (Homebrew, where to put the folder, `config.json` values) and the list of what the port still lacks (`setup.sh`, `launchd` update jobs, a `.command` wrapper, synced-folder detection). |

## Things outside the folder that point into it

| Item | Points at | Notes |
|---|---|---|
| Desktop shortcut `PDFSearch.lnk` | `PDFSearch-RUN.bat` | Created by setup; recreate if the batch file is renamed or moved. |
| Task Scheduler jobs "PDFSearch update at logon" and "PDFSearch update 2-hourly" | `tools\auto-index.bat` | Re-run `tools\install-auto-update-task.bat` after any move or rename. |
| Startup-folder shortcut `PDFSearch update at logon.lnk` (managed PCs only) | `tools\auto-index.bat` | Stands in for the logon task where Task Scheduler refuses one; `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup`. Same re-run rule. |
| Hosts-file alias `pdfsearch` | `127.0.0.1` | Convenience only; shows "Not secure" in Chrome, so `http://localhost:5055/` is the recommended address. |
| Claude project "PDFSearch Server" | `CLAUDE.md` (copy) | Keep the copy current when `CLAUDE.md` changes. |
