# PDFSearch — file inventory

Every file in the program folder, what it does, and where it lives. Kept
alongside `CLAUDE.md`, which refers here rather than repeating the list.
Last revised 23 December 2026 (1.12.1).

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
  PDFSearch-RUN.bat            start PDFSearch           (desktop shortcut target)
  PDFSearch-SETUP.bat          one-click install on a new PC
  PDFSearch-UPDATE.bat         fetch + apply the latest commits from GitHub (how every computer gets a change)
  PDFSearch-PUSH.bat           commit + push a change made by hand (the exception since 1.11.0)
  PDFSearch-DEPLOY.bat         copy the program + PDFs to the research VM and (re)start it there
  PDFSearch-CLONE.cmd          one-file bootstrap for a colleague (clone, then offer setup)
  CLAUDE.md, CLAUDE-log.md     guidance for Claude; decisions and history
  LICENSE                      GNU AGPL v3.0
  config\                      config.json (local) and config.example.json
  index\                       index.db (+ -wal, -shm), index.lock while indexing, auto-index.log (local)
  desktop.ini                  the folder's icon in Explorer; made by tools\set-folder-icon.bat (local)
  .gitignore, .gitattributes   git housekeeping
  app\                         the program (its words in app\ui\, its look in app\static\)
  images\                      the Windows icon
  tests\                       the checks of the program and its pages
  .github\                     builds and publishes a release for each version
  dist\                        what make_release.py builds            (local)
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
| `PDFSearch-RUN.bat` | Starts PDFSearch in a window of its own, with no console: `.venv\Scripts\pythonw.exe app\app.py --window` (1.12.0). Makes the `.venv` on the first run, finding Python per-user without PATH. `console`: the start as before, the purple "PDF SEARCH SERVER" window (in Windows Terminal where installed) and the browser; with `--min` that window is minimised. |
| `PDFSearch-CLONE.cmd` | The one file to give a colleague. Opens a non-elevated PowerShell window, clones the repository into `%USERPROFILE%\Utilities\PDFSearch` (or `git pull`s an existing checkout), then offers to run `PDFSearch-SETUP.bat`. Needs Git for Windows; the private repository prompts for a GitHub sign-in on first use. |
| `PDFSearch-SETUP.bat` | One-click installation on a new PC, needing no administrator rights: has `tools\install-components.ps1` check for Python, Flask, PyMuPDF, SQLite, PDF.js and Tesseract OCR and install what is missing (1.13.0), discards any copied `.venv`/`index\` (after confirmation), asks for the PDF folder and the index folder (refusing OneDrive/Google Drive/Dropbox/iCloud), writes `config\config.json`, creates the desktop shortcut (via `tools\install-desktop-shortcut.bat`), calls `tools\install-auto-update-task.bat /quiet` for the update jobs and starts PDFSearch. `/check` only reports the components. With `PDFSEARCH_SETUP_PDFS` set (and `_INDEX`, `_OCR`, `_NOSTART`) it asks nothing, which is how a release is tried in Windows Sandbox. Not for bringing a copy up to date: it begins afresh and deletes the index. |
| `PDFSearch-PUSH.bat` | Commits and pushes to GitHub. Since 1.11.0 the exception: Claude sessions push from their own clone, so this is for a change made by hand on this computer. Runs `tools\push.ps1` with the execution policy bypassed for that script only. Authentication is Git Credential Manager's stored GitHub login, so it must be run from Windows (Claude's shell on Hannah can commit but not push). |
| `PDFSearch-UPDATE.bat` | How every computer gets a change (since 1.11.0): fetches and applies the latest commits from GitHub after a Claude session has pushed, or on the machine that did *not* commit them. Runs `tools\pull.ps1`, same execution-policy arrangement. |
| `PDFSearch-DEPLOY.bat` | Puts the program on the UniMelb research VM (runs `tools\deploy.ps1`): scp of a clean copy to `~/pdfsearch`, one run of the PDF mirror, then `server/remote_setup.sh` over ssh. Needs the VPN and the machine's SSH key. See `server\README-SERVER.md`. |
| `LICENSE` | (1.12.1) PDFSearch's licence: the full text of the GNU Affero General Public License v3.0. In the release. |
| `CLAUDE.md` | Guidance for Claude: rules, where it runs, how development is done. A copy is in the "PDFSearch Server" Claude project. |
| `CLAUDE-log.md` | Status and decisions, newest first, and `CLAUDE.md` as it stood before 1.12.0. |
| `config\config.json` *(local)* | This machine's settings, written by the Settings page since 1.12.0 (the one before is kept as `config.json.bak`): `roots` (folders to index), `db` (index path, relative to the program folder), `ocr`, `ocr_language`, `tesseract`, `open_command`, `port` (5055), `extensions`, and `server` (true only on the VM: hides and refuses the desktop-only actions). Written by setup (which creates the folder); machine-specific, so not in the repository. A relative `db` is resolved against the program root, not `config\`; the default is `"db": "index/index.db"`. |
| `config\config.example.json` | Template showing every key, with placeholder paths. |
| `index\index.db`, `index.db-wal`, `index.db-shm` *(local)* | The SQLite/FTS5 index and its write-ahead-log files, in their own folder. Delete all three to rebuild from nothing (or use the Rebuild button). `indexer.py` creates the folder if it is missing. |
| `index\auto-index.log` *(local)* | Appended to by every unattended update (`tools\auto-index.bat`). Kept with the index so the root holds only hand-launched files. Once it passes about 1 MB the batch file renames it to `auto-index.previous.log` (replacing the last one) and starts afresh. |
| `index\index.lock` *(local, transient)* | Exists only while an index run is in progress; holds the pid, start time and whether the web server or the command line started it. Stops the Task Scheduler job and the web server's Update button indexing at the same time (the second reports "another index run is in progress"). A lock whose pid is no longer running (the server window closed mid-run, a crash, a reboot) is taken over at once, as is an unreadable lock older than six hours. Delete it by hand only if a run has plainly died. |
| `.gitignore` | Keeps `.venv`, `__pycache__`, `index\`, logs, `config\config.json` and (1.11.2) any copy kept beside it as `config.json.*`, `.claude\` and `transcribed\` (finished copies of collection PDFs with embedded transcriptions, awaiting copying into the collection) out of the repository. |
| `.gitattributes` | Line-ending rules: `.bat`, `.ps1` and `.txt` are CRLF on checkout; `.py`, `.html`, `.md`, `.json`, `.sh` are LF. |

## `app\` — the program

| File | What it does |
|---|---|
| `app.py` | The Flask application and the start of the program. Pages `/`, `/issues`, `/settings`, `/help`; `/view`, `/pdf`, `/page` for a hit; `/export.csv`, `/issues.csv`; `/status`, `/ping`; and by POST only `/reindex`, `/stop`, `/open`, `/reveal`, `/open-path`, `/settings/...`, `/outside`. `who_may_ask()` looks at every request first. `main()`: the port, the window, a second start. |
| `indexer.py` | Builds and updates the index. Walks `roots`, extracts page text with PyMuPDF; when `ocr` is on, Tesseract reads pages that have no text layer, image pages carrying only a residual line (a copyright stamp on a scan), and pages whose text extracts as symbols (fonts without a Unicode mapping), rendered to a fixed pixel size so tiny ClearScan pages work. Stores `docs`, `pages`, two FTS5 tables (`fts_stem` with Porter stemming, `fts_exact`), fts5vocab tables for token positions, `issues` and `meta`. Incremental by file size and mtime; an OCR run revisits files flagged scanned/partial/symbols. `diagnose()` classifies each file's pages (blank by design, needs OCR, symbols, OCR'd and still empty) into the Issues types. The year is the four-digit year in the file name. Reads `config\config.json` from the program folder (the parent of `app\`) and resolves a relative `db` against it. Runnable directly (`--rebuild`, `--ocr`). |
| `settings.py` | (1.12.0) What the Settings page does: checks and writes the folders and OCR in `config.json`, lists a folder for the Browse box, tests OCR on a page with known words. |
| `window.py` | (1.12.0, after Qualcite's) Finds Edge and opens it in app mode with a profile of PDFSearch's own; says whether the window is open, brings it forward, shows a message box. Makes no connection. |
| `wording.py` | (1.12.0, after Qualcite's) Reads `ui\wording.txt` and `ui\help.txt` and gives the pages each entry. |
| `ui\wording.txt` | The headings, labels, buttons and pop-ups of the pages. Adam edits it: `docs\HOWTO-wording.md`. |
| `ui\help.txt` | The text of Help, in the same form. |
| `query.py` | Query-language parser → AST → FTS5 expression. Implicit/explicit AND, OR, binary NOT, phrases, prefix `*`, `w/N` (unordered proximity → FTS5 NEAR), `pre/N` (ordered), chains, `(a OR b)` groups as proximity operands. Precedence: proximity > NOT > AND > OR. |
| `version.py` | The version number, `__version__` (MAJOR.MINOR.PATCH, meaning in the file's docstring). The only place it is written. A new number pushed to `main` makes a release. |
| `search.py` | Runs a parsed query: FTS lookup, exact evaluation of `pre/N` from token positions, grouping of page hits by document (BM25), snippets, filters (folder, filename, year range), stemming/exact mode. |
| `templates\base.html` | What every page has: the bar at the top, the foot, the strip that shows the index being worked on; the macros for i buttons, pop-ups and index buttons. |
| `templates\index.html` | The Search page: the band with the query and filters, the results, the line about the index, and the pane. |
| `templates\help.html` | Lays out Help, each section folding (1.13.0); the words are in `ui\help.txt`. |
| `templates\the_index.html` | (1.13.0) The Index page (`/index`): how the index stands, how its last update went, the three buttons, where things are. A section of the Settings page until then. |
| `templates\issues.html` | PDFs that could not be read, by cause; open and folder buttons; CSV export. |
| `templates\page.html` | The indexed text of one page with the matches marked; shown in the pane. |
| `static\icon.svg` | The icon, in the bar and on the window. As a Windows icon: `images\PDFSearch.ico`. |
| `templates\settings.html` | (1.12.0) The Settings page: the collection, OCR, reading a hit, colours (1.13.0: the sections fold, the theme is chosen here, and the index has `the_index.html`). |
| `static\app.css` | (1.12.0) The whole look: colours as tokens, light and dark; five more themes as blocks of the same tokens (1.13.0). |
| `static\app.js` | (1.12.0) What every page needs: the size buttons, pop-ups, the strip, requests, the folding of sections (1.13.0), and `focusSnippet()`. |
| `static\results.js` | (1.12.0) The Search page: recent searches, the pane, the PDF viewer's outline, the arrow keys. |
| `static\settings.js` | (1.12.0) The Settings page and its Browse box. |
| `static\pdfjs\` | Mozilla PDF.js 5.4 prebuilt viewer (`build\`, `web\`, `LICENSE`), opened as `web\viewer.html?file=…#page=N&search=terms`. Third-party; do not edit. |

## `tools\` — helper scripts

| File | What it does |
|---|---|
| `index.bat` | Command-line indexing from the program folder: `index.bat` (incremental), `index.bat --rebuild`, `index.bat --ocr`. Creates `.venv` if missing. |
| `auto-index.bat` | Unattended incremental update, run by Task Scheduler or the Startup-folder shortcut; appends to `index\auto-index.log` (creating `index\` if needed, rotating the log at about 1 MB). Exits silently if `.venv` is absent. |
| `make-test-pdfs.py` | Writes nine small synthetic PDFs (named `firstauthorYEAR`, one encrypted, one containing `p < 0.05`, two image-only "scans" with a residual text line — one on ClearScan-sized 90×130 pt pages — and one with blank pages) to a folder (default `%TEMP%\pdfsearch-test\pdfs`) for testing indexing and query changes without touching the real collection. Run with `.venv\Scripts\python.exe`. |
| `test_pdfsearch.py` | The tests: the query parser (expected FTS5 expression and error message for each case) and an end-to-end run that indexes the synthetic PDFs in a temporary folder and checks proximity, ordering, filters, sorting, HTML escaping of snippets, the Issues classification of scans and blank pages, an OCR run over the scans (when Tesseract is found, on the PATH or via `config\config.json`), the missing-root guard and the lock; plus unit cases for `text_quality_issue()` and `diagnose()`. `.venv\Scripts\python.exe tools\test_pdfsearch.py` (or `-m pytest tools`). Add a case whenever the query language changes. |
| `make_release.py` | (1.12.0) Builds `dist\PDFSearch-<version>.zip`, the copy without development files, from a list of what goes in; `--check` uses the program from the zip. See `RELEASING.md`. |
| `Check-on-Windows.bat` | Runs `tools\test_pdfsearch.py` and `tests\test_app.py` with the `.venv` on the computer in front of you and prints the computer name, version, Python version, commit and the number of uncommitted tracked files, to paste to Claude. Invented PDFs in a temporary folder only. |
| `reset-ocr-issues.py` | One-off repair (1.10.7): turns *No recoverable text* (`no_text`) rows back into *Scanned, no text layer* so the next **Update with OCR** revisits them. Needed on an index whose OCR run happened without Tesseract before 1.10.7 (the VM's first pass). Reads `config\config.json`; safe to repeat. `.venv\Scripts\python.exe tools\reset-ocr-issues.py` (VM: `.venv/bin/python tools/reset-ocr-issues.py`). |
| `diagnose-issues.py` | Looks closely at the files on the Issues page (or at the files/folders given): structure check and font kinds with whether they carry ToUnicode maps (both through `pikepdf`, if it has been installed by hand into the `.venv`; otherwise those two lines say so), encryption, producer/creator, page counts by class, a sample of the bad text and a trial OCR of one bad page at the indexer's render size, with a verdict per file; `--out file.csv` writes the findings. Read-only. |
| `deploy.ps1` | The PowerShell behind `PDFSearch-DEPLOY.bat`: warns if the working copy is uncommitted, checks ssh, stages a copy without `.venv`/`.git`/`index`/`config.json`, writes `DEPLOYED_COMMIT.txt`, scp's it, calls `sync-pdfs.ps1`, then runs `remote_setup.sh` on the VM and prints the URL and the remaining one-time steps. |
| `sync-pdfs.ps1` | Mirrors the collection (the `roots` in `config\config.json`, sub-folders included) onto `~/PDFs` on the VM over ssh: one `ssh find` lists what the VM has (name, size, mtime), the local folder is compared (size, mtime ±2 s), new and changed PDFs go up as `tar` streams piped through `ssh` in batches of 250 (via a generated `.cmd`, since PowerShell 5.1 cannot pipe bytes), VM-only files are deleted with a list sent by `scp`. Uses Windows' built-in `tar.exe`, `ssh.exe`, `scp.exe`; nothing goes through the SSHFS drive (robocopy onto it hung, 8 Nov 2026). `-Log` appends to `index\sync-pdfs.log` (rotated at ~1 MB). Exit 3 and no action when the VM cannot be reached. Several roots go into `PDFs/<folder name>/` each. |
| `sync-pdfs.bat` | What the Task Scheduler job runs (and a hand-run mirror): `sync-pdfs.ps1 -Log` from the program folder. |
| `install-sync-task.bat` | Registers "PDFSearch sync PDFs to VM 2-hourly" (from 08:00, interactive, `sync-pdfs.bat`). Run on **one** machine only — the one that holds the collection. Removal command in its header. |
| `minimise-window.ps1` | Run in the background by `PDFSearch-RUN.bat console --min` once the window title is set: waits up to 10 s for the "PDF SEARCH SERVER" window and minimises it (`-Force`), because Windows Terminal ignores both `start /min` and a shortcut's "Run: Minimized". It waits for the window to be visible, checks that the minimise stuck (Windows Terminal re-shows the window while starting) and retries for up to 15 s; `-Log` appends a trace to `%TEMP%\pdfsearch-minimise.log`. Without `-Force` it acts only when its own console is minimised, which only the classic console reports. |
| `install-desktop-shortcut.bat` | Puts (or replaces) `PDFSearch.lnk` on this user's desktop — wherever Windows says the desktop is, OneDrive-redirected or not — pointing at `PDFSearch-RUN.bat` with the program folder as working directory; with PDFSearch's icon; `/console` makes a shortcut to the console start, `/min` the same with that window minimised. Called by `PDFSearch-SETUP.bat` (`/quiet`); double-click it on its own after the program folder moves or the launcher is renamed. No administrator rights needed. |
| `install-components.ps1` | (1.13.0) Checks for the open-source components PDFSearch runs on and installs the ones that are missing, for this user only: Python 3.11+ (winget, else the signed installer from python.org), `.venv`, Flask and PyMuPDF (pip), Tesseract OCR if wanted (winget, else the Tesseract project's installer, checked against a SHA-256 in the script); Microsoft's Visual C++ runtime, put into `.venv` with the `msvc-runtime` package where Windows lacks it and PyMuPDF therefore does not load; SQLite's FTS5, PDF.js and Edge are checked only. Prints a table and exits 1 if something needed is missing. `-CheckOnly` changes nothing; `-Ocr ask\|yes\|no`; `-NoWinget`; `-ResultFile`. Called by `PDFSearch-SETUP.bat`. The versions it downloads are named at its top. |
| `set-folder-icon.bat` | (1.12.2) Gives the program folder PDFSearch's icon in Explorer: writes `desktop.ini` in the program folder (hidden, system; not in git) naming `images\PDFSearch.ico` by a relative path, and marks the folder read-only so that Windows reads it. Called by `PDFSearch-RUN.bat` (`/quiet`) when there is no `desktop.ini`; double-click it to put the icon back. No administrator rights needed. |
| `install-auto-update-task.bat` | Registers (or replaces) the jobs that run `auto-index.bat`: "PDFSearch update 2-hourly" (from 08:00, interactive; a plain `schtasks` job that standard users may create) and "PDFSearch update at logon" (5 minutes after logon), the latter tried three ways because a managed PC refuses `schtasks /SC ONLOGON` to a standard user: `schtasks`, then `Register-ScheduledTask -AtLogOn` scoped to the user, then a shortcut `PDFSearch update at logon.lnk` in the user's Startup folder (`cmd /c timeout 300 & auto-index.bat`, minimised). Prints which route it used; `/quiet` suppresses the pause (used by setup); exit code 0/1/2 = both / 2-hourly only / neither. Run once per machine, and again if the program folder moves. Removal commands are in its header. |
| `PDFSearch-requirements.txt` | The packages pip installs into `.venv` (Flask, PyMuPDF, …). Referenced by the run, setup and index scripts as `tools\PDFSearch-requirements.txt`. |
| `pull.ps1` | The PowerShell behind `PDFSearch-UPDATE.bat`: works in the program folder, refuses to run over uncommitted local edits (push or discard them first), fetches, reports the incoming commits, then `git pull --ff-only` (or `--rebase` if this copy also has unpushed commits), says which version it went from and to and reminds you to restart the server (1.11.0), says when this copy holds commits GitHub lacks, warns when `tools\PDFSearch-requirements.txt` changed so the `.venv` can be refreshed with `PDFSearch-SETUP.bat`, and waits for Enter. |
| `push.ps1` | The PowerShell behind `PDFSearch-PUSH.bat`: works in the program folder, lists uncommitted changes and asks for a commit message, which is led by the version from `app\version.py` — Enter gives `v1.1.2`, typing a note gives `v1.1.2: note` (it warns if the number is the same as in the last commit). Commits, tags the commit `v1.1.2` if no such tag exists, fetches, pushes commits and tags (`--follow-tags`), and waits for Enter so the result can be read. Falls back to a timestamped message if `version.py` is missing. |

## `tests\`, `images\`, `.github\`

| File | What it does |
|---|---|
| `tests\test_app.py` | (1.12.0) The checks of everything round the engine: who may ask, the pages, the words, the settings, the index job, the window (with a stand-in for Edge, not on Windows), the release list. |
| `tests\browser_check.py` | (1.12.0) Drives the pages in Chromium: the pane, the keys, the sizes, four widths, contrast in light and dark. Needs Playwright. |
| `tests\window_on_windows.py` | (1.12.0) Starts the release copy with `PDFSearch-RUN.bat` on GitHub's Windows machine and closes its window. |
| `tests\sandbox\Start-Trial.ps1` | (1.13.0) Tries the release's setup on a clean Windows: builds the zip, makes the invented PDFs, starts Windows Sandbox on them, waits, and prints what each trial said. Run on a Windows computer that has the Sandbox feature; about five minutes. |
| `tests\sandbox\wrapper.ps1` | (1.13.0) Runs inside the sandbox at logon: makes a standard user, runs `trial.cmd` as that user and then as the sandbox's administrator, and copies the logs out. Turns Smart App Control off there, which otherwise makes an installer take a quarter of an hour. |
| `tests\sandbox\trial.cmd` | (1.13.0) One trial, inside the sandbox: unzip, `PDFSearch-SETUP.bat /check`, setup without questions, `/check` again, index with OCR, start as the shortcut does, ask for a page of text and a scanned page. Each step ends in a `RESULT` line. |
| `images\PDFSearch.ico` | The icon for Windows (16 to 256 px), used by the desktop shortcut and, through `desktop.ini`, for the program folder in Explorer. |
| `.github\workflows\release.yml` | Tests, builds and publishes a release when `app\version.py` changes on `main`. |

## `docs\` — notes and licences

| File | What it does |
|---|---|
| `FILES.md` | This inventory. |
| `CHANGELOG.md` | What changed in each version, newest first, with the version-number rules. Started at 1.1.2 (8 Nov 2026). |
| `PDFSearch-README.md` | User documentation: installation, query syntax, OCR, limitations, acknowledgements. (GitHub shows only a file named exactly `README.md` on the repository front page, so this one is read from the file list.) |
| `INSTALL-ON-A-NEW-PC.txt` | Plain-language steps for installing on another computer with `PDFSearch-SETUP.bat`. |
| `DESIGN.md` | (1.12.0) How the program is put together, and why. |
| `RELEASING.md` | (1.12.0) What a release holds and how one is made. |
| `HOWTO-settings.md`, `HOWTO-wording.md` | (1.12.0) Choosing the folders; changing the words on the pages. |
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
