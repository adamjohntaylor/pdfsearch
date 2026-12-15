# CLAUDE.md — PDFSearch

Guidance for Claude when working on this project. Last revised 15 December 2026 (1.11.3).

## What it is

**PDFSearch** is a local, dtSearch-style full-text search tool for Adam's PDF
collection, built with Claude to replace Acrobat Catalog's proximity search
(Nitro PDF Pro, his current PDF editor, has no equivalent). It indexes every
page of every PDF under the configured folders and answers queries with
Boolean, phrase, wildcard and proximity operators; a hit opens the PDF in the
browser at that page with the terms highlighted.

It superseded an earlier command-line attempt ("PDF Catalog", pypdf-based,
December 2025), whose files have been deleted. The one idea carried over from
it was extraction diagnostics (see Issues below).

## Where it lives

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

## Portability (macOS / Linux)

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

## Shared instance on the research VM (1.6.0, 8 Nov 2026; mirror rewritten 1.10.2)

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

## Architecture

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

## UI (as of 7 Nov 2026)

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

## State of play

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

## How development is done (from 1.11.0, 15 Dec 2026)

The same way as Qualcite (Adam, 15 Dec 2026). GitHub is where the program is
changed; every computer is a copy that only pulls.

1. **A session attaches the repository** `adamjohntaylor/pdfsearch` (with
   push access), clones it into its own workspace and stays on `main`. No
   forks and no branches: commits go onto `main` and are pushed to `main`.
2. **It works and tests there.** `pip install -r
   tools/PDFSearch-requirements.txt`, then `python -B tools/test_pdfsearch.py`
   (synthetic PDFs in a temporary folder). Say plainly what was and was not
   tested: the clone is Linux, so batch files, PowerShell, `os.startfile`,
   Task Scheduler and the Tesseract path are **not** exercised there.
3. **It bumps the version and pushes.** `app\version.py`, a line in
   `docs\CHANGELOG.md`, commit message `v1.11.0: note` (the form
   `push.ps1` uses), then push `main`. **A version pushed by a session is
   deliberately untagged** (Adam, 15 Dec 2026): a session's connection to
   GitHub refuses tags, and he would rather not add them by hand. The
   commit message carries the number, so a version is found with
   `git log --oneline`. Do not ask him to tag, and do not report a missing
   tag as a fault. The tags up to `v1.10.14` stay; `PDFSearch-PUSH.bat`
   still tags a change he pushes himself.
4. **Adam runs `PDFSearch-UPDATE.bat`** on each computer (Hannah, the
   laptop, the researcher desktop), restarts the server there, and for the VM
   runs `PDFSearch-DEPLOY.bat` from an updated machine. For anything
   Windows-side he runs `tools\Check-on-Windows.bat` and pastes the result.

**A session does not edit a computer's program folder.** A connected folder
(e.g. `D:\Users\adam\Utilities\pdfSearch` on Hannah) is for reading and
diagnosis only: looking at `config\config.json`, logs, the installed `.venv`,
what Windows actually has. Ask for it read-only. The copy that is run is
therefore always a committed version, `PDFSearch-UPDATE.bat` never meets
local edits, and nothing stray is swept into a commit. If a computer's copy
is found with uncommitted edits, tell Adam; do not build on them.

A session never runs the program against the real index or collection.

## Conventions for future work

- Make changes in a clone of the repository and push `main`, never in a
  computer's program folder (see "How development is done"). Windows batch
  files must stay CRLF, shell scripts LF (`.gitattributes` enforces both);
  `.bat`, `.cmd` and `.ps1` files stay pure ASCII.
- Every computer is brought up to date with `PDFSearch-UPDATE.bat` (it
  refuses to pull over uncommitted edits). `PDFSearch-PUSH.bat` is only for a
  change Adam has made by hand on one computer; run `PDFSearch-UPDATE.bat`
  on the others afterwards.
- Anything that touches the operating system (opening files, paths, scheduled
  jobs) must keep working on macOS and Linux: branch on `sys.platform` via
  the helpers in `app.py`, never call `os.startfile` or `explorer` directly.
- Any new query feature: parser + `fts()` in `query.py`, verify against FTS5
  syntax, document in `templates/help.html` with a "try" example and in the
  syntax popup if it belongs at a glance.
- Template edits show on the next page load; `app.py`/`indexer.py` edits need
  the server restarted (close the console window, run `PDFSearch-RUN.bat`). Do not
  restart while an index job is running unless the user agrees (interruption
  is safe: committed files are kept, the next update resumes).
- Never run a rebuild of the real index without asking.
- Keep the index out of synced folders everywhere, and never share one index
  between two hosts (see the VM section).
- Anything for the VM goes in `server\` (Linux, LF) or `tools\*.ps1` (Windows
  side); after changing `app.py` or the templates, check once that every new
  URL goes through `url_for` so the `/pdfsearch` prefix still works.
- When a file is added, moved or renamed: update `docs\FILES.md`, this file,
  and the copies of both in the Claude project knowledge.
- **Versioning (from 1.1.2, 8 Nov 2026):** the number lives only in
  `app\version.py` (`__version__`); `app.py` shows it in the header after
  "By ajt", in the footer, in the console banner and in `/status`. Bump it
  with every change that is pushed (PATCH for fixes and cosmetics, MINOR for
  a feature, MAJOR when the index must be rebuilt or the config rewritten)
  and add a line to `docs\CHANGELOG.md` in the same commit. A session does
  the same by hand when it pushes (message `v1.11.0: note`; deliberately no
  tag, see "How development is done"). `PDFSearch-PUSH.bat`
  reads the number, uses it as the commit message (`v1.1.2`, or
  `v1.1.2: note`), tags the commit `v1.1.2` and pushes the tag with it, so a
  forgotten bump shows up as its warning "the last commit had the same number".
- Test query or indexing changes against a small folder of synthetic PDFs
  before touching the real collection: `python -B tools/test_pdfsearch.py`
  in the session's clone (on Windows `.venv\Scripts\python.exe
  tools\test_pdfsearch.py`, or `tools\Check-on-Windows.bat`) does this in a
  temporary folder; add a case to
  `PARSER_CASES` for every change to the query language.
