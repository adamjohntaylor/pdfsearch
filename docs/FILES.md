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
branch `main`). Since 1.11.0 changes are made in a Claude session's own clone of it and pushed;
the computers only run `PDFSearch-UPDATE.bat` (see `CLAUDE.md`, "How development is done").
Everything below is in the repository except the rows marked
*local*, which `.gitignore` keeps out.

## Layout at a glance

```
pdfSearch\
  PDFSearch-RUN.bat            start the server          (desktop shortcut target)
  PDFSearch-SETUP.bat          one-click install on a new PC
  PDFSearch-UPDATE.bat         fetch + apply the latest commits from GitHub (how every computer gets a change)
  PDFSearch-PUSH.bat           commit + push a change made by hand (the exception since 1.11.0)
  PDFSearch-DEPLOY.bat         copy the program + PDFs to the research VM and (re)start it there
  PDFSearch-CLONE.cmd          one-file bootstrap for a colleague (clone, then offer setup)
  CLAUDE.md                    guidance for Claude (project knowledge)
  config\                      config.json (local) and config.example.json
  index\                       index.db (+ -wal, -shm), index.lock while indexing, auto-index.log (local)
  .gitignore, .gitattributes   git housekeeping
  app\                         the program
  tools\                       helper scripts and the Python requirements
  docs\                        README, notes, licences, this inventory
  mac\                         macOS / Linux launcher and notes (the root is Windows-only)
  server\                      the shared instance on the UniMelb research VM (setup, Apache, timer)
  .venv\                       private Python environment       (local)
  .git\  .claude\              repository metadata; Claude Code settings (local)
```

## Root

| File | What it does |
|---|---|
| `PDFSearch-RUN.bat` | Starts the server. Re-opens itself in Windows Terminal when `wt.exe` is installed (so the address in the banner is a Ctrl+clickable link; `--no-wt` skips this), sets up the purple "PDF SEARCH SERVER" console (100×37, 3000-line scroll-back), finds Python 3 without relying on PATH, creates `.venv` and installs the requirements on first run, then runs `app\app.py`. The desktop shortcut `PDFSearch.lnk` points here. |
| `PDFSearch-CLONE.cmd` | The one file to give a colleague. Opens a non-elevated PowerShell window, clones the repository into `%USERPROFILE%\Utilities\PDFSearch` (or `git pull`s an existing checkout), then offers to run `PDFSearch-SETUP.bat`. Needs Git for Windows; the private repository prompts for a GitHub sign-in on first use. |
| `PDFSearch-SETUP.bat` | One-click installation on a new PC, needing no administrator rights: installs Python 3.13 per-user via winget if absent, discards any copied `.venv`/`index\` (after confirmation), builds the environment, asks for the PDF folder and the index folder (refusing OneDrive/Google Drive/Dropbox/iCloud), offers Tesseract OCR and (1.10.12) Windows Terminal via winget, writes `config\config.json`, creates the desktop shortcut (via `tools\install-desktop-shortcut.bat`), calls `tools\install-auto-update-task.bat /quiet` for the update jobs and starts the server. |
| `PDFSearch-PUSH.bat` | Commits and pushes to GitHub. Since 1.11.0 the exception: Claude sessions push from their own clone, so this is for a change made by hand on this computer. Runs `tools\push.ps1` with the execution policy bypassed for that script only. Authentication is Git Credential Manager's stored GitHub login, so it must be run from Windows (Claude's shell on Hannah can commit but not push). |
| `PDFSearch-UPDATE.bat` | How every computer gets a change (since 1.11.0): fetches and applies the latest commits from GitHub after a Claude session has pushed, or on the machine that did *not* commit them. Runs `tools\pull.ps1`, same execution-policy arrangement. |
| `PDFSearch-DEPLOY.bat` | Puts the program on the UniMelb research VM (runs `tools\deploy.ps1`): scp of a clean copy to `~/pdfsearch`, one run of the PDF mirror, then `server/remote_setup.sh` over ssh. Needs the VPN and the machine's SSH key. See `server\README-SERVER.md`. |
| `CLAUDE.md` | Guidance for Claude: what the program is, conventions, state of play. A copy is the project knowledge of the "PDFSearch Server" Claude project. |
| `config\config.json` *(local)* | This machine's settings: `roots` (folders to index), `db` (index path, relative to the program folder), `ocr`, `ocr_language`, `tesseract`, `open_command`, `port` (5055), `extensions`, and `server` (true only on the VM: hides and refuses the desktop-only actions). Written by setup (which creates the folder); machine-specific, so not in the repository. A relative `db` is resolved against the program root, not `config\`; the default is `"db": "index/index.db"`. |
| `config\config.example.json` | Template showing every key, with placeholder paths. |
| `index\index.db`, `index.db-wal`, `index.db-shm` *(local)* | The SQLite/FTS5 index and its write-ahead-log files, in their own folder. Delete all three to rebuild from nothing (or use the Rebuild button). `indexer.py` creates the folder if it is missing. |
| `index\auto-index.log` *(local)* | Appended to by every unattended update (`tools\auto-index.bat`). Kept with the index so the root holds only hand-launched files. Once it passes about 1 MB the batch file renames it to `auto-index.previous.log` (replacing the last one) and starts afresh. |
| `index\index.lock` *(local, transient)* | Exists only while an index run is in progress; holds the pid, start time and whether the web server or the command line started it. Stops the Task Scheduler job and the web server's Update button indexing at the same time (the second reports "another index run is in progress"). A lock whose pid is no longer running (the server window closed mid-run, a crash, a reboot) is taken over at once, as is an unreadable lock older than six hours. Delete it by hand only if a run has plainly died. |
| `.gitignore` | Keeps `.venv`, `__pycache__`, `index\`, logs, `config\config.json` and (1.11.2) any copy kept beside it as `config.json.*`, `.claude\` and `transcribed\` (finished copies of collection PDFs with embedded transcriptions, awaiting copying into the collection) out of the repository. |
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
| `Check-on-Windows.bat` | (1.11.0) Runs `test_pdfsearch.py` with the `.venv` on the computer in front of you and prints the computer name, version, Python version, commit and the number of uncommitted tracked files, to paste to Claude, whose sessions work in a clone and cannot run Windows. Synthetic PDFs in a temporary folder only; the real index and collection are never read. |
| `reset-ocr-issues.py` | One-off repair (1.10.7): turns *No recoverable text* (`no_text`) rows back into *Scanned, no text layer* so the next **Update with OCR** revisits them. Needed on an index whose OCR run happened without Tesseract before 1.10.7 (the VM's first pass). Reads `config\config.json`; safe to repeat. `.venv\Scripts\python.exe tools\reset-ocr-issues.py` (VM: `.venv/bin/python tools/reset-ocr-issues.py`). |
| `diagnose-issues.py` | Looks closely at the files on the Issues page (or at the files/folders given): structure check and font kinds with whether they carry ToUnicode maps (both through `pikepdf`, if it has been installed by hand into the `.venv`; otherwise those two lines say so), encryption, producer/creator, page counts by class, a sample of the bad text and a trial OCR of one bad page at the indexer's render size, with a verdict per file; `--out file.csv` writes the findings. Read-only. |
| `deploy.ps1` | The PowerShell behind `PDFSearch-DEPLOY.bat`: warns if the working copy is uncommitted, checks ssh, stages a copy without `.venv`/`.git`/`index`/`config.json`, writes `DEPLOYED_COMMIT.txt`, scp's it, calls `sync-pdfs.ps1`, then runs `remote_setup.sh` on the VM and prints the URL and the remaining one-time steps. |
| `sync-pdfs.ps1` | Mirrors the collection (the `roots` in `config\config.json`, sub-folders included) onto `~/PDFs` on the VM over ssh: one `ssh find` lists what the VM has (name, size, mtime), the local folder is compared (size, mtime ±2 s), new and changed PDFs go up as `tar` streams piped through `ssh` in batches of 250 (via a generated `.cmd`, since PowerShell 5.1 cannot pipe bytes), VM-only files are deleted with a list sent by `scp`. Uses Windows' built-in `tar.exe`, `ssh.exe`, `scp.exe`; nothing goes through the SSHFS drive (robocopy onto it hung, 8 Nov 2026). `-Log` appends to `index\sync-pdfs.log` (rotated at ~1 MB). Exit 3 and no action when the VM cannot be reached. Several roots go into `PDFs/<folder name>/` each. |
| `sync-pdfs.bat` | What the Task Scheduler job runs (and a hand-run mirror): `sync-pdfs.ps1 -Log` from the program folder. |
| `install-sync-task.bat` | Registers "PDFSearch sync PDFs to VM 2-hourly" (from 08:00, interactive, `sync-pdfs.bat`). Run on **one** machine only — the one that holds the collection. Removal command in its header. |
| `minimise-window.ps1` | Run in the background by `PDFSearch-RUN.bat --min` once the window title is set: waits up to 10 s for the "PDF SEARCH SERVER" window and minimises it (`-Force`), because Windows Terminal ignores both `start /min` and a shortcut's "Run: Minimized". It waits for the window to be visible, checks that the minimise stuck (Windows Terminal re-shows the window while starting) and retries for up to 15 s; `-Log` appends a trace to `%TEMP%\pdfsearch-minimise.log`. Without `-Force` it acts only when its own console is minimised, which only the classic console reports. |
| `install-desktop-shortcut.bat` | Puts (or replaces) `PDFSearch.lnk` on this user's desktop — wherever Windows says the desktop is, OneDrive-redirected or not — pointing at `PDFSearch-RUN.bat` with the program folder as working directory; `/min` makes the shortcut pass `--min` so the server window starts minimised. Called by `PDFSearch-SETUP.bat` (`/quiet`); double-click it on its own after the program folder moves or the launcher is renamed. No administrator rights needed. |
| `install-auto-update-task.bat` | Registers (or replaces) the jobs that run `auto-index.bat`: "PDFSearch update 2-hourly" (from 08:00, interactive; a plain `schtasks` job that standard users may create) and "PDFSearch update at logon" (5 minutes after logon), the latter tried three ways because a managed PC refuses `schtasks /SC ONLOGON` to a standard user: `schtasks`, then `Register-ScheduledTask -AtLogOn` scoped to the user, then a shortcut `PDFSearch update at logon.lnk` in the user's Startup folder (`cmd /c timeout 300 & auto-index.bat`, minimised). Prints which route it used; `/quiet` suppresses the pause (used by setup); exit code 0/1/2 = both / 2-hourly only / neither. Run once per machine, and again if the program folder moves. Removal commands are in its header. |
| `PDFSearch-requirements.txt` | The packages pip installs into `.venv` (Flask, PyMuPDF, …). Referenced by the run, setup and index scripts as `tools\PDFSearch-requirements.txt`. |
| `pull.ps1` | The PowerShell behind `PDFSearch-UPDATE.bat`: works in the program folder, refuses to run over uncommitted local edits (push or discard them first), fetches, reports the incoming commits, then `git pull --ff-only` (or `--rebase` if this copy also has unpushed commits), says which version it went from and to and reminds you to restart the server (1.11.0), says when this copy holds commits GitHub lacks, warns when `tools\PDFSearch-requirements.txt` changed so the `.venv` can be refreshed with `PDFSearch-SETUP.bat`, and waits for Enter. |
| `push.ps1` | The PowerShell behind `PDFSearch-PUSH.bat`: works in the program folder, lists uncommitted changes and asks for a commit message, which is led by the version from `app\version.py` — Enter gives `v1.1.2`, typing a note gives `v1.1.2: note` (it warns if the number is the same as in the last commit). Commits, tags the commit `v1.1.2` if no such tag exists, fetches, pushes commits and tags (`--follow-tags`), and waits for Enter so the result can be read. Falls back to a timestamped message if `version.py` is missing. |

## `docs\` — notes and licences

| File | What it does |
|---|---|
| `FILES.md` | This inventory. |
| `CHANGELOG.md` | What changed in each version, newest first, with the version-number rules. Started at 1.1.2 (8 Nov 2026). |
| `PDFSearch-README.md` | User documentation: installation, query syntax, OCR, limitations, acknowledgements. (GitHub shows only a file named exactly `README.md` on the repository front page, so this one is read from the file list.) |
| `INSTALL-ON-A-NEW-PC.txt` | Plain-language steps for installing on another computer with `PDFSearch-SETUP.bat`. |
| `THIRD-PARTY-LICENCES.txt` | Licence texts for the bundled components: Flask, PyMuPDF (AGPL v3), SQLite, PDF.js (Apache 2.0), Tesseract (Apache 2.0); the summary table also names pikepdf (MPL 2.0, carrying qpdf, Apache 2.0), which `tools\diagnose-issues.py` uses only if installed by hand, and gunicorn (MIT, with its licence text), installed on the shared server copy only. Linked from Help > Acknowledgements. |

## `mac\` — macOS / Linux

The root is deliberately Windows-only; anything for a Mac lives here. The
Python program needs no changes (`app.py` opens and reveals files through
`open_in_default_app` / `reveal_in_file_manager`, which branch on
`sys.platform`). The port is **on hold** beyond these basics (Nov 2026).

| File | What it does |
|---|---|
| `PDFSearch-RUN.sh` | Starts the server from a Terminal: `cd`s to the program folder (its parent), needs `python3` on PATH, creates `.venv` and installs `tools\PDFSearch-requirements.txt` on first run, then runs `app/app.py`. Counterpart of `PDFSearch-RUN.bat` without the console cosmetics. LF line endings, executable bit set. |
| `README-MAC.md` | Hand-installation steps for a Mac (Homebrew, where to put the folder, `config.json` values) and the list of what the port still lacks (`setup.sh`, `launchd` update jobs, a `.command` wrapper, synced-folder detection). |

## `server\` — the shared instance on the UniMelb research VM

The same program served to a browser from `rs-l-e4ji5i` (`attaylo@172.26.148.156`)
at `https://ataylor.apps.cloud.unimelb.edu.au/pdfsearch/`, behind an Apache
password. The VM holds its own copy of the PDFs (`~/PDFs`, mirrored from
OneDrive by the Windows task above) and builds its own index (`~/PDFIndex/`);
`"server": true` in its `config.json` hides the desktop-only actions. Full
account in `README-SERVER.md`.

| File | What it does |
|---|---|
| `README-SERVER.md` | How the pieces fit (ingress → Apache → gunicorn), first installation, keeping the PDFs in step, the runbook and cautions. |
| `config.server.json` | Template for the VM's `config\config.json`: roots `~/PDFs`, db `~/PDFIndex/index.db` (`~` is expanded by `load_config`), OCR on, Tesseract from PATH, port 8095, `"server": true`. Copied once by `remote_setup.sh`; afterwards edited on the VM. |
| `remote_setup.sh` | Run on the VM after every deploy (by `deploy.ps1`): venv, requirements + gunicorn, config if absent, systemd `--user` units `pdfsearch.service` (gunicorn, `SCRIPT_NAME=/pdfsearch`, 1 worker × 4 threads) and `pdfsearch-index.service`/`.timer` (half past every hour), lingering, health check against `/pdfsearch/help`. |
| `auto-index.sh` | What the timer runs: `app/indexer.py` incremental, appended to `~/PDFIndex/auto-index.log`, rotated at ~1 MB. Counterpart of `tools\auto-index.bat`; the same `index.lock` keeps it from colliding with the page's buttons. |
| `server_bootstrap.sh` | Once, with sudo: `python3-venv`, `tesseract-ocr`, `apache2-utils`; refuses a port another service or Apache conf already uses; writes `/etc/apache2/conf-available/pdfsearch.conf` (ProxyPass + basic auth), creates `/etc/apache2/pdfsearch.htpasswd` interactively, `configtest`, reload. `--password` only changes the password. |

## Things outside the folder that point into it

| Item | Points at | Notes |
|---|---|---|
| Desktop shortcut `PDFSearch.lnk` | `PDFSearch-RUN.bat` | Created by setup via `tools\install-desktop-shortcut.bat`; re-run that if the batch file is renamed or moved. |
| Task Scheduler jobs "PDFSearch update at logon" and "PDFSearch update 2-hourly" | `tools\auto-index.bat` | Re-run `tools\install-auto-update-task.bat` after any move or rename. |
| Startup-folder shortcut `PDFSearch update at logon.lnk` (managed PCs only) | `tools\auto-index.bat` | Stands in for the logon task where Task Scheduler refuses one; `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup`. Same re-run rule. |
| Task Scheduler job "PDFSearch sync PDFs to VM 2-hourly" (one machine) | `tools\sync-pdfs.bat` | Re-run `tools\install-sync-task.bat` after a move or rename. |
| On the VM: `~/pdfsearch`, `~/PDFs`, `~/PDFIndex`, `~/.config/systemd/user/pdfsearch*`, `/etc/apache2/conf-available/pdfsearch.conf`, `/etc/apache2/pdfsearch.htpasswd` | `server\` scripts | Created by `remote_setup.sh` / `server_bootstrap.sh`; see `server\README-SERVER.md`. |
| Hosts-file alias `pdfsearch` | `127.0.0.1` | Convenience only; shows "Not secure" in Chrome, so `http://localhost:5055/` is the recommended address. |
| Claude project "PDFSearch Server" | `CLAUDE.md` (copy) | Keep the copy current when `CLAUDE.md` changes. |
