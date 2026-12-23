# CLAUDE-log.md — status and decisions

Newest first. Add a row; never overwrite one. What each version changed is in `docs/CHANGELOG.md`; this file is for
decisions, what was found, and what is still to do.

| Date | What |
|---|---|
| 2026-12-23 | **1.13.0 became 2.0.0, decided by Adam** ("this new release should go to 2.0.0"), after 1.13.0 had been pushed and released. The same program with the number changed; where the files said 1.13.0 they now say 2.0.0, and the rows below keep the number they were written under. An exception to the rule that MAJOR means the index must be rebuilt: it need not be. The release and tag `v1.13.0` are still on GitHub, for Adam to delete or keep. |
| 2026-12-23 | **1.13.0, from a Claude Code session on the laptop, at Adam's request** (the same exception as 1.12.2 below). Asked for, in his words: "the release needs a setup that checks for and installs all those components on the user's device. Construct it and then check it using windows sandbox"; "Creat five more theme alternatives and make the theme selectable in Settings"; the sections of Settings collapsible, shut at first, with Expand All and Collapse All; a Return to Top link at the foot of each; "take the Index section out of Settings and place it inside a new separate page ... 'Index' which sits immediately to the left of Settings"; the same folding and links for Help. |
| 2026-12-23 | **Found in Windows Sandbox:** the 1.12 releases cannot start on a new Windows. PyMuPDF needs `msvcp140.dll` (Microsoft's Visual C++ runtime), which a clean Windows lacks; GitHub's machine has it, so the release check there passed. The `msvc-runtime` package alone does not mend it: it puts the DLLs in `.venv\Scripts`, and in an environment Windows looks beside the Python the environment was made from. Setup now copies `msvcp140*.dll` beside PyMuPDF. **`PDFSearch-RUN.bat` and `tools\index.bat` still make a `.venv` of their own when there is none, without this**: on a new computer, run Setup. |
| 2026-12-23 | **Tried in Windows Sandbox** (`tests\sandbox\Start-Trial.ps1`; no Python, Tesseract, winget or runtime there), as a standard user and as an administrator: Setup without questions installs Python 3.13.17 from python.org, Flask, PyMuPDF, the runtime and Tesseract 5.5.0 (for a standard user in `%LocalAppData%\Programs`, for an administrator in `Program Files`), writes the settings, makes the shortcut and both scheduled jobs; nine invented PDFs indexed with OCR; started with `PDFSearch-RUN.bat`, Edge window up; a proximity search and the two scanned files found. **Not tried:** the winget ways (as on the laptop before), Setup's questions answered by hand, Hannah, a Mac. The pages: `tests/browser_check.py`, 149 checks, every theme light and dark at contrast 4.5. |
| 2026-12-23 | **Decided by the session, for Adam to overrule:** the themes are derived from the plum one (same luminance, another hue) and named midnight, forest, claret, lagoon, graphite; the theme is kept by the window or browser, not in `config.json`; which sections are open is kept only while the window is open; the wording names `settings.index.*` became `index.page.*`; the runtime comes from PyPI's `msvc-runtime` (Microsoft's terms, not open source, not in the zip); Tesseract's installer is checked by a SHA-256 written in the script (its signature does not verify), so a newer Tesseract means a new hash. **Adam's own edits that day, kept:** *Autosaved as soon as you choose* under *Reading a hit* (used under *Colours* too), and the sentence about asking him for the source of the shared copy taken out of Help. **For him to weigh:** the AGPL asks that those who use a copy over a network be offered its source; that sentence was the offer. |
| 2026-12-23 | **Found:** in Help the heading *The pane: page text, or the PDF* had not shown since 1.12.0 (`{#pane}` took the reading pane's styles). Now `{#reading-pane}`. |
| 2026-12-23 | **1.12.2, the folder's icon on every computer**, asked for by Adam from a Claude Code session on the laptop (an exception to "a session does not edit a computer's program folder", at his request). The laptop's stale edit was discarded (`docs\FILES.md` row, `app\static\icon.ico`, the `desktop.ini` with an absolute path) and the folder brought from 1.10.13 to 1.12.1. **Decided by the session, for Adam to overrule:** `desktop.ini` is written on each computer by `tools\set-folder-icon.bat` (called by `PDFSearch-RUN.bat` when there is none) and stays in `.gitignore`, not kept in git as first said: Windows rewrites it when the folder's view is customised, which would make `PDFSearch-UPDATE.bat` refuse, and git cannot carry the read-only mark the folder needs. **Tried on the laptop:** the script, and the tests. **Not tried:** Hannah, the researcher desktop. |
| 2026-12-23 | **1.12.1. Licence decided by Adam:** "for PDFSearch, let's go with GNU Affero General Public License v3.0". Recorded as version 3.0 only, as he named it; "or any later version" can be added later, but could not be taken back. This closes the open row below. Still for him to settle: whether the University owns it (IP Policy MPF1320), which would bear on the copyright line. |
| 2026-12-23 | **1.12.0, PDFSearch brought up to Qualcite's standard**, asked for by Adam ("check out all the work that has been done in Qualcite. Let's bring PDFSearch up to that standard"). Read: Qualcite 6.3.0. Taken over: the window of its own, the Settings page, the words in files, the size buttons, the refusal of other sites' requests, the release built from a list, unit and browser checks, a design document. |
| 2026-12-23 | **Decided by Adam while it was being built:** Qualcite's design sensibilities, yes, "but PDFSearch requires its own look in terms of colours and appearance"; and a release version "that excludes all of the development files in the repository copy". |
| 2026-12-23 | **Found:** until 1.12.0 a page of any website open in the same browser could make PDFSearch delete and rebuild its index, or open files, by posting a form to `localhost:5055` (tried against 1.11.3: accepted). Refused since. |
| 2026-12-23 | **Decided by the session, for Adam to overrule:** a release is published for every new version number pushed, with no tag made by hand; the index buttons are on the Settings page, with *Update index* also at the foot of the Search page; the console start is kept (`PDFSearch-RUN.bat console`); Setup no longer offers Windows Terminal, which only the console start uses. |
| 2026-12-23 | **Tried on Windows by GitHub, before the release:** the tests, the release zip, `PDFSearch-RUN.bat`, the Edge window, a second start, closing the window. **Not tried:** `PDFSearch-SETUP.bat`, the desktop shortcut, opening a PDF in Nitro, a managed computer. Adam: `PDFSearch-UPDATE.bat`, start it, and `tools\Check-on-Windows.bat` if anything looks wrong. |
| 2026-12-23 | **Found on the laptop** (read only): 1.10.13 installed, with an uncommitted edit made that morning: `app\static\icon.ico` added (the folder's icon, named by `desktop.ini`) and its row in `docs\FILES.md`. The same icon is in the repository as `images\PDFSearch.ico`. `PDFSearch-UPDATE.bat` refuses until the edit to `docs\FILES.md` is discarded. |
| 2026-12-23 | **Release 1.12.0 published** on the repository's Releases page, made by GitHub from the new number. |
| 2026-12-23 | **Open, Adam's to decide:** PDFSearch's own licence. Qualcite's (CC BY-NC-SA 4.0) does not suit a program that uses PyMuPDF, which is AGPL v3: the AGPL does not allow a non-commercial condition on the whole. The release says the source goes with it, and names no licence for PDFSearch itself. |

## Before 1.12.0

What follows is `CLAUDE.md` as it stood at 1.11.3, kept whole. Where it differs from `docs/DESIGN.md`, that file prevails.

### What it is

**PDFSearch** is a local, dtSearch-style full-text search tool for Adam's PDF
collection, built with Claude to replace Acrobat Catalog's proximity search
(Nitro PDF Pro, his current PDF editor, has no equivalent). It indexes every
page of every PDF under the configured folders and answers queries with
Boolean, phrase, wildcard and proximity operators; a hit opens the PDF in the
browser at that page with the terms highlighted.

It superseded an earlier command-line attempt ("PDF Catalog", pypdf-based,
December 2025), whose files have been deleted. The one idea carried over from
it was extraction diagnostics (see Issues below).

### Where it lives

- Program: `D:\Users\adam\Utilities\pdfSearch` on **Hannah** (Adam's own PC).
  Not in OneDrive — the `.venv` and the index would otherwise be synced.
  Layout (since 7 Nov 2026): the root holds only the three hand-launched
  batch files (`PDFSearch-RUN.bat`, `PDFSearch-SETUP.bat`,
  `PDFSearch-PUSH.bat`), `CLAUDE.md`, `config\` (holding `config.json` and `config.example.json`)
  and `index\` (the index files); code is in `app\` (with `templates\` and `static\`), helper
  scripts and `PDFSearch-requirements.txt` in `tools\`, the README, notes,
  licences and the file inventory in `docs\`, and everything macOS/Linux in
  `mac\` (the root is Windows-only by decision). **`docs\FILES.md` is the
  authoritative list of every file, what it does and where it lives — read it
  before touching the layout, and update it whenever a file is added, moved
  or renamed.** `indexer.py` resolves `config\config.json` and a relative `db`
  against `ROOT` (the parent of `app\`); the `tools\*.bat` files `cd` to
  `%~dp0..`.
- Repository: `https://github.com/adamjohntaylor/pdfsearch` (private; branch
  `main`). **Since 1.11.0 it is where changes are made:** a session works in
  its own clone and pushes `main`; the computers only pull (see "How
  development is done" below). `PDFSearch-PUSH.bat` (runs `tools\push.ps1`:
  commits anything uncommitted after asking for a message, then pushes; needs
  Windows, where Git Credential Manager holds the GitHub login) is kept for a
  change Adam makes by hand. `.gitignore` excludes `.venv`,
  `index\`, logs, `config\config.json` (template: `config.example.json`
  beside it), any copy kept beside it as `config.json.*` (1.11.2) and
  `.claude/`.
- Collection: `O:\Nota Bene\PDFs` (OneDrive; ~4,800 PDFs, flat folder, files
  named `firstauthorYEAR.pdf`, e.g. `Foucault2007.pdf`, suffixes like `2019a`).
- Index: `index\index.db` (`"db": "index/index.db"` in `config\config.json`;
  a relative path is resolved against the program root).
- Python 3.13 installed per-user via winget at
  `%LocalAppData%\Programs\Python\Python313`; `PDFSearch-RUN.bat`/`tools\index.bat` locate it
  there directly, without relying on PATH.
- Tesseract OCR is installed at `C:\Program Files\Tesseract-OCR` and named in
  `config\config.json`.
- URL: `http://localhost:5055/` (Ctrl+clickable in the server window when it runs in Windows Terminal, 1.10.12). A hosts-file alias `pdfsearch` also exists;
  it shows "Not secure" in Chrome (only localhost/127.0.0.1 are exempt), so
  localhost is the recommended address.
- University laptop (managed device, standard user): installed 7 Nov 2026 at
  `C:\Users\attaylo\Utilities\PDFSearch` via `PDFSearch-CLONE.cmd` then
  `PDFSearch-SETUP.bat`, indexing `V:\PDFs`; Python and Tesseract per-user
  under `%LocalAppData%\Programs`. Planned: Adam's son Josh's **Mac** at
  Christmas (see Portability below).
- Managed-device rule: nothing in the installation may need administrator
  rights. Standard users there can create a 2-hourly `schtasks` job but get
  "Access is denied" for `/SC ONLOGON`, so `tools\install-auto-update-task.bat`
  tries the logon job three ways (schtasks, `Register-ScheduledTask -AtLogOn`
  scoped to the user, then a Startup-folder shortcut) and reports which worked.

### Portability (macOS / Linux)

The Python code is platform-neutral: Flask and PyMuPDF have macOS wheels,
paths go through `pathlib`, and `app.py` opens and reveals files through two
helpers (`open_in_default_app`, `reveal_in_file_manager`) that branch on
`sys.platform` (`os.startfile` / `open` / `xdg-open`). Everything Mac-specific
lives in `mac\` — **the root stays Windows-only** (Adam's decision, 7 Nov
2026): `mac\PDFSearch-RUN.sh` is the launcher (expects `python3` on PATH,
e.g. Homebrew; `cd`s to its parent) and `mac\README-MAC.md` holds the
hand-installation steps and the to-do list. **Deliberately not done** (on
hold): `mac\setup.sh`, a `launchd` equivalent of the Task Scheduler jobs, a
Finder-launchable `.command` wrapper, and macOS sync-folder detection
(`~/Library/CloudStorage`, `~/Library/Mobile Documents`). On a Mac,
`tesseract` can be left `null` in `config.json` when Homebrew has put it on
PATH. Any future Mac file goes in `mac\`, never the root.

### Shared instance on the research VM (1.6.0, 8 Nov 2026; mirror rewritten 1.10.2)

The same code runs on the UniMelb research VM `rs-l-e4ji5i`
(`attaylo@172.26.148.156`; SSH and the SSHFS drive need the University VPN)
at **https://ataylor.apps.cloud.unimelb.edu.au/pdfsearch/**, behind an Apache
basic-auth password (the index is the full text of copyrighted papers; never
open it up). Chain: apps.cloud ingress → VM Apache :80 `ProxyPass /pdfsearch`
→ gunicorn `127.0.0.1:8095` with `SCRIPT_NAME=/pdfsearch` (systemd `--user`
unit `pdfsearch.service`, 1 worker × 4 threads so the index thread and
`/status` behave as on Windows). Everything Linux-side is in `server\`; the
root stays Windows-only. Do not touch the other projects on the VM (QGIS on
80/443, PostgreSQL 5432, VNC 5901, Aristides 8090).

- **Data flow.** PDFs are added only to the OneDrive collection on Windows.
  `tools\sync-pdfs.ps1` (Task Scheduler job "PDFSearch sync PDFs to VM
  2-hourly", registered by `tools\install-sync-task.bat` on **one** machine,
  the researcher desktop) mirrors it onto `~/PDFs` on the VM over ssh: `ssh
  find` listing, size/mtime comparison, `tar | ssh tar` in batches, deletions
  by list. The home folder is `/home/unimelb.edu.au/attaylo`, **not**
  `/home/attaylo` — hence `~/...` in the VM config, expanded by `load_config`.
  The researcher desktop also has an SSHFS mount `Q:` of that home
  (`\\sshfs.k\attaylo@172.26.148.156`); it is **not** used: `robocopy /MIR`
  onto it hung after one file (8 Nov). The VM indexes its own copy into
  `~/PDFIndex/index.db` at half past every hour
  (`pdfsearch-index.timer` → `server/auto-index.sh`) and from the page's
  buttons. No index is ever shared between hosts: SQLite over SSHFS opens and
  even runs WAL (tested 8 Nov), but its locks are not seen by the other host.
- **Server mode.** `"server": true` in the VM's `config.json` (from
  `server\config.server.json`, copied once by `remote_setup.sh` and then edited
  on the VM) sets `SERVER_MODE` in `app.py`: `open in app` / `show in folder`
  are not rendered, `/open`, `/reveal`, `/open-path` abort 404 via
  `desktop_only()`, Issues shows a *view* link, help explains. Templates get
  `server_mode` from the context processor. Every URL must go through
  `url_for` (the viewer redirect and the `/status` fetches were the two
  absolute paths; fixed in 1.6.0) so the `/pdfsearch` prefix holds.
- **Deploy.** A session pushes `main` → `PDFSearch-UPDATE.bat` on the machine
  that deploys (the deploy copies that machine's program folder) →
  `PDFSearch-DEPLOY.bat`
  (`tools\deploy.ps1`: scp a clean copy to `~/pdfsearch`, run the mirror, run
  `server/remote_setup.sh`, health check). The deploy restarts the service, so
  not during an index job. First time only, with sudo:
  `server/server_bootstrap.sh` (packages, Apache conf, password; refuses a port
  already in use — change `"port"` on the VM if 8095 is taken, which has not
  yet been verified). Runbook in `server\README-SERVER.md`.
- **Status (8 Nov 2026):** written on the researcher desktop, not yet pushed.
  One deploy attempted: program copied to `~/pdfsearch`, `remote_setup.sh`
  failed on the `/home/attaylo` paths (now mended automatically), the robocopy
  mirror hung (replaced in 1.10.2 by the ssh/tar mirror). The user's `projects`
  symlink in the home folder points to `/var/www/qgis/projects` — do not put
  anything under it. The desktop's own `config.json` must keep
  `"db": "index/index.db"` (it briefly pointed at `Q:/PDFIndex/index.db`,
  which is the VM's index).

### Architecture

Four Python modules in `app\`: `app.py` (Flask routes: search, viewer,
page text, CSV export, issues, open/reveal, reindex in a background thread,
status JSON, help), `indexer.py` (PyMuPDF extraction with optional Tesseract
OCR; SQLite with `docs`, `pages`, FTS5 `fts_stem`/`fts_exact`, fts5vocab
positions, `issues`, `meta`; incremental by size+mtime; year from the file
name), `query.py` (parser → AST → FTS5; AND/OR/NOT, phrases, prefix `*`,
`w/N`, `pre/N`, groups; precedence proximity > NOT > AND > OR) and
`search.py` (FTS lookup, exact `pre/N` evaluation, BM25 grouping, snippets,
filters). Templates in `app\templates\`, the untouched PDF.js 5.4 viewer in
`app\static\pdfjs\`. The batch files, PowerShell script, config keys and
documents are all described, one row each, in **`docs\FILES.md`** (a copy is
in this project as `claude/FILES.md`).

### UI (as of 7 Nov 2026)

Search page: full-width query box with an *i* popup (syntax at a glance),
Search button; filter row with **matching** (Stemming / Exact, with *i*),
**folder contains** (*i*), **filename contains** (*i*; the author filter under
the naming convention), **year from–to** (*i*; from the file name). Results:
cards per document, page hits with snippets (~40 words), "page text",
"open in app", "show in folder", CSV export, FTS expression shown. Footer:
Index folders / Program location / Index paths; buttons Update index, Update
with OCR, Rebuild from scratch (the last opens a confirmation popup explaining
the implications). While a job runs the three buttons are greyed and pressing
one opens a popup saying what is underway, since when, and progress. Header
shows "Issues (n)" when extraction problems exist, Settings and Help.

Settings (1.4.0, 8 Nov 2026): a dialog in `base.html` (so it is on every
page; since 1.5.1 one `.setrow` per setting: a short label, a `<select>`,
and the explanation in the row's `title`). Choices: (1) the split direction of the page-text/PDF pane:
"below the results" (horizontal, the default; `body.split`) or "beside the
results" (vertical; `body.split.side`, pane down the right-hand half, resized
by the `#pane-grip` on its left edge). Kept client-side in `localStorage`
under `pdfsearch.split`; nothing is stored on the server. Below 820px the
vertical split falls back to the bottom pane. (2) (1.5.0) the view a clicked
hit opens first, `pdfsearch.view` = `text` (default) or `pdf`; `paneMode` is
initialised from it, reset to it on close and on a hit in another paper, and
an explicit "page text" link still forces `text`. (3) (1.9.0) `pdfsearch.zoom`:
how the PDF.js viewer sizes the page in the pane — `split` (default: `page-fit`
in the vertical split above 820px, `auto` below the results), `page-fit`,
`page-width` or `auto`; `openPane()` appends `?zoom=` to the `/view` URL via
`withZoom()`/`paneZoom()` only for the pane, and `view_pdf()` in `app.py` puts
it in the viewer hash (`#page=N&zoom=…&search=…`). For `page-fit`,
`holdWholePage()` (1.9.1) re-seats the page at its top on the find
controller's events for 4 s after the iframe loads, because the `search=`
highlight otherwise scrolls the match into view and leaves the page part-way
down; any wheel/key/click in the viewer stops it. Any future setting goes in
the same dialog and the same key family (`pdfsearch.*`).

Keyboard (1.7.0, 8 Nov 2026): with the focus on a snippet or a file name,
Down/Up step from snippet to snippet and, past the last snippet of a document,
on to the next document — its first snippet if it is expanded, otherwise its
file name (which stays collapsed; the file name of an expanded document is not
a stop); Up mirrors this. Right expands the current document (on an expanded
file name: moves to its first snippet); Left collapses it and focuses the file
name. Landing on a snippet opens it in the pane after 120 ms (a collapsed file
name previews its first hit page without unfolding). Code: the IIFE after
`toggleAll()` in `index.html` (`sequence()` lists every row, marking which are
stops; `land()` focuses, scrolls clear of the pane/status strip and opens);
it calls `openFromLink(a)` in `base.html`, the hit-opening half of the click
handler. The focused row is tinted `--surface-2`; `.hit .snip a` is a block.
Documented in `help.html#keyboard`.

Snippet in focus (1.10.0–1.10.4): `openFromLink()` renders the hit's snippet
with `markedText()` (each `<mark>` wrapped in ⟦ ⟧), passes it as `?snip=` to
the page-text URL and keeps it in `paneSnip` for the viewer. `focusSnippet(root,
snip, selector, doc)` in `base.html` (available inside the pane too, since
`page.html` extends `base.html`) reduces both the snippet and the container's
text to letters and digits (NFKC, lower-case — the indexed text has soft
hyphens where PDF.js has hyphens), tries the whole snippet, else each marked
term with 12 (then 4) characters of context, and classes the `<mark>`s /
PDF.js `.highlight`s inside the found stretch `.focus` (3 px accent outline,
offset 2 px; in the viewer via an injected `<style>`). `page.html` scrolls the
first to centre; `outlineSnippetInViewer()` re-runs on the find/text-layer
events.

Persistent pane (1.8.0, 8 Nov 2026): in the vertical split (`body.side`,
window > 820px) with results on screen, `panePersistent()` is true: the pane
opens with the first hit on load (`openFirstHit()`, also run by `setSplit`)
and `closePane()` blanks the pane (`blankPane()`: iframe emptied, name and
bar links hidden) instead of closing it unless called with `force` (only the
pane's close button does); the click-outside closer skips it altogether. The bottom pane keeps the come-and-go behaviour.

Layout (8 Nov 2026): fluid. `base.html` sets `--gutter` (16–40px, scaling
with the window) and `--content-max` (1600px); `main` fills the window up to
that cap rather than a fixed 900px column. Below 820px the result rows switch
from their grid columns to wrapping flex, "search within" takes its own line,
the footer paths stack and dialogs go full-width; below 560px the Search
button drops under the query box. `issues.html` and `help.html` let their
nowrap table cells wrap at the same breakpoint. Check any new layout at ~420,
~760, ~1280 and ~1900px before committing.

1.2.0 (8 Nov 2026): the result row is `title (minmax(16ch, 20ch); 40ch until 1.4.3, 30ch until 1.4.4) ·
pages/hits · folder · actions` (the year column was dropped in 1.4.2: the
year is in the file name); the file name is never cut by Jinja, only by
CSS ellipsis; "open in app"/"show in folder" (`.acts`) appear on hover, focus
or open (always below 820px). Before the first query a `.start` section shows
the collection size, six example-query chips and the recent searches (from
`localStorage`, shared with the "recent searches…" dropdown). The FTS5
expression is a "query as sent" `<details>` at the end of the summary line.
All colours are tokens on `:root` in `base.html` with a
`prefers-color-scheme: dark` set — **never write a hex colour in a template;
add or reuse a token.** `:focus-visible` draws a 2px accent ring everywhere.
`toggleAll()` lives in its own script block outside the indexing conditional
(it was inside it until 1.2.0, so the links were dead unless a job ran).
Counts use `'{:,}'.format(...)`.

Issues page: files grouped by cause (scanned/no text layer, some pages
image-only, encoding/symbols, no recoverable text, encrypted, corrupt,
unknown), red = nothing indexed, amber = partly; open/folder buttons; CSV
export. Rows are replaced whenever a file is re-examined, so the count falls
as problems are fixed.

Extraction and OCR (1.3.0, 8 Nov 2026, after examining all 28 flagged files
on the laptop — see `claude/ISSUES-DIAGNOSIS-2026-11-08.md` in the project
knowledge): `ocr_page()` renders to a fixed pixel size (`OCR_TARGET_PX`,
2200 px on the long edge, never under 200 dpi), because ClearScan files have
~90×130 pt pages that a 200 dpi render made unreadable. OCR is attempted on
pages with no text, on image pages (`image_cover()` ≥ `IMAGE_PAGE_COVER`)
with under `OCR_SHORT_TEXT` characters (a residual stamp), and on pages
failing `text_quality_issue()` (fonts without ToUnicode); the OCR result is
kept when it has more words (`word_count()`), and symbol text OCR cannot
better is dropped. `diagnose()` works from per-page records (`chars`,
`quality`, `cover`, `scan_like`, `ocr_tried`): blank pages (no text, no
image, or a flat render per `page_is_uniform()`) are never faults;
`scanned_pdf` / `partial_extraction` mean "OCR not yet run over these
pages"; `no_text` means OCR ran and found nothing. The incremental skip
revisits `scanned_pdf`, `partial_extraction` and `encoding_issues` rows on an
OCR run. `tools\diagnose-issues.py` is the read-only investigation script.

Console: one line per file actually processed (`HH:MM:SS [n/total] indexed
Name.pdf (p pages)`), start and summary lines; Werkzeug request logging is
silenced. MuPDF warnings (e.g. zlib errors in damaged streams) print but are
not failures.

### State of play

- First full index on Hannah completed 7 Nov 2026 (4,789 files), followed by
  an OCR pass. A rebuild (needed after the file-name-only year rule) was
  started later that day and interrupted about halfway so the index files
  could be moved into `index\`; the next **Update index** resumes it.
- Automatic updates and the desktop shortcut are installed on Hannah. After
  the 7 Nov reorganisation the two Task Scheduler jobs must be re-registered
  once (`tools\install-auto-update-task.bat`) so they point at the moved
  `auto-index.bat`; the desktop shortcut is refreshed by
  `tools\install-desktop-shortcut.bat` (1.10.3), which targets
  `PDFSearch-RUN.bat` (the batch file was renamed on 7 Nov).
- 7 Nov 2026: installation made managed-device friendly (`PDFSearch-CLONE.cmd`
  bootstrap; setup calls `install-auto-update-task.bat /quiet`; desktop
  shortcut path taken from Windows, not assumed). On the laptop the first
  setup run registered only the 2-hourly task; re-run
  `tools\install-auto-update-task.bat` once to add the logon update.
- Not yet installed on Josh's Mac. The macOS port beyond the basics above
  is on hold.

- 8 Nov 2026 (on the laptop; push, then `PDFSearch-UPDATE.bat` on Hannah): an
  unavailable root (e.g. `V:` unmapped off-campus) no longer empties the index;
  snippets and page text are HTML-escaped (`p < 0.05` used to break the page);
  `index\index.lock` stops two indexers running at once; `auto-index.log` is
  rotated at ~1 MB; a second launch of the server just opens the browser; an
  interrupted rebuild shows a banner until a full pass completes; results can
  be sorted by relevance, year or file name and their file names copied as
  citation keys; parser errors name the problem; tests in
  `tools\test_pdfsearch.py` with synthetic PDFs from `tools\make-test-pdfs.py`.
- 8 Nov 2026, **1.1.2**: version numbering introduced (`app\version.py`,
  `docs\CHANGELOG.md`), fluid layout, "Clear" button. The server must be
  restarted once for the version to appear (`app.py` changed).
- 8 Nov 2026, **1.2.0** (on the laptop, templates only): expand/collapse-all
  fix, year column, hover-revealed row actions, empty state, "query as sent",
  px typography, focus rings, dark mode, Issues "when" column. **1.2.1**: dark
  resting border on the query box (`--q-border`); collection figures removed
  from the empty state.
- 8 Nov 2026, **1.3.0** (on the laptop): OCR render size, OCR triggers,
  Issues classification, `no_text` type, `tools\diagnose-issues.py`, tests
  (see `docs\CHANGELOG.md`). Not yet pushed; run `PDFSearch-PUSH.bat`, then
  `PDFSearch-UPDATE.bat` on Hannah; restart the server on both, then run
  **Update with OCR** once on each. **1.3.1**: documentation and licence
  summary only. **1.3.2**: `diagnose-issues.py` uses pikepdf (optional,
  hand-installed into the `.venv`) for its structure check instead of a
  `qpdf` command; setup deliberately unchanged. The 22 handwritten pages (Brooks2013, Sanbar2013 pp. 7–15,
  Duignan notes) were transcribed and embedded as invisible text layers;
  the finished copies are in `transcribed\` under the laptop's program
  folder (not in the repository) awaiting copying over the originals in
  `V:\PDFs`, after which the Issues page should be empty.

- 8 Nov 2026, **1.6.0** (on the researcher desktop `rcp-w11rd-9q40c`, a third
  Windows machine with the program at `C:\Users\attaylo\Utilities\PDFSearch`,
  the collection at `C:\Users\attaylo\OneDrive - The University of
  Melbourne\Nota Bene\PDFs` and the SSHFS drive `Q:`): the shared VM instance —
  see the section above. To do, in order: push; `PDFSearch-DEPLOY.bat`;
  `sudo bash ~/pdfsearch/server/server_bootstrap.sh` over ssh;
  `tools\install-sync-task.bat`; **Update with OCR** on the VM page;
  `PDFSearch-UPDATE.bat` on Hannah and the laptop.

- 15 Dec 2026, **1.10.14**: gunicorn added to the licence acknowledgements
  (the last change made in place on Hannah). **1.11.0**: development moved to
  the Qualcite way, made and pushed from a session's clone; see the next
  section. `tools\Check-on-Windows.bat` has not yet been run on Windows. To
  do: `PDFSearch-UPDATE.bat` on Hannah, the laptop and the researcher desktop.
  `config\config.json.broken-2026-11-14` (Hannah's config of 14 Nov with a
  second root typed with backslashes, which is not valid JSON; kept aside when
  it was mended) was swept into the 1.10.14 commit by `push.ps1`'s
  `git add -A`. **1.11.2**: removed from the repository at Adam's word, which
  also removes it from each computer at its next update, and `.gitignore` now
  keeps out `config/config.json.*`. Paths in `config.json` take forward
  slashes.
