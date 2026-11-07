# CLAUDE.md — PDFSearch

Guidance for Claude when working on this project. Last revised 7 November 2026.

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
  Layout (since 7 Nov 2026): the root holds only what is launched by hand
  (`run.bat`, `setup.bat`, `push.bat`), `config.json`, `requirements.txt`,
  the docs and the index; code is in `app\` (with `templates\` and
  `static\`), helper scripts in `tools\`, notes and licences in `docs\`.
  `indexer.py` resolves `config.json` and a relative `db` against `ROOT`
  (the parent of `app\`); the `tools\*.bat` files `cd` to `%~dp0..`.
- Repository: `https://github.com/adamjohntaylor/pdfsearch` (private; branch
  `main`). Pushes must be run from Windows, where Git Credential Manager
  holds the GitHub login; the Linux shell Claude uses on Hannah can commit
  but not authenticate. Adam double-clicks `push.bat` (runs `push.ps1`:
  commits anything uncommitted after asking for a message, then pushes). `.gitignore` excludes `.venv`,
  `index.db`, logs, `config.json` (template: `config.example.json`) and
  `.claude/`.
- Collection: `O:\Nota Bene\PDFs` (OneDrive; ~4,800 PDFs, flat folder, files
  named `firstauthorYEAR.pdf`, e.g. `Foucault2007.pdf`, suffixes like `2019a`).
- Index: `index.db` beside the program (`"db": "index.db"` in config.json).
- Python 3.13 installed per-user via winget at
  `%LocalAppData%\Programs\Python\Python313`; `run.bat`/`index.bat` locate it
  there directly, without relying on PATH.
- Tesseract OCR is installed at `C:\Program Files\Tesseract-OCR` and named in
  config.json.
- URL: `http://localhost:5055/`. A hosts-file alias `pdfsearch` also exists;
  it shows "Not secure" in Chrome (only localhost/127.0.0.1 are exempt), so
  localhost is the recommended address.
- Planned further installations: the university laptop (own index of the
  same OneDrive collection) and Adam's son Josh's PC at Christmas, both via
  `setup.bat`.

## Architecture

| File | Role |
|---|---|
| `app\app.py` | Flask routes: `/` search, `/view/<doc>/<page>` (PDF.js viewer, hits highlighted), `/pdf/...` (serves the file), `/page/<id>` (indexed text with marks), `/export.csv`, `/issues`, `/issues.csv`, `/open/<doc>`, `/reveal/<doc>`, `/reindex` (POST, background thread), `/status` (JSON, polled by the page), `/help`. Template auto-reload is on. |
| `app\indexer.py` | Walks `roots`, extracts page text with PyMuPDF (OCR fallback via Tesseract when enabled), keeps `docs`, `pages`, two FTS5 tables (`fts_stem`, Porter; `fts_exact`), fts5vocab instance tables (token positions), `issues`, `meta`. Incremental by size+mtime; an OCR run revisits files flagged scanned/partial. Year is the four-digit year in the file name (PDF dates ignored). |
| `app\query.py` | Parser → AST → FTS5 expression. Grammar: implicit/explicit AND, OR, binary NOT, phrases, prefix `*` (also on the last word of a phrase), `w/N` (unordered proximity → FTS5 NEAR), `pre/N` (ordered), chains, `(a OR b)` groups as proximity operands. Precedence: proximity > NOT > AND > OR. |
| `app\search.py` | Runs the FTS query, evaluates the AST exactly for `pre/N` using token positions, groups page hits by document (BM25), snippets, filters (folder, filename, year range), stemming/exact mode. |
| `app\templates\` | `base.html` (styles, header with "By ajt", Issues/Help links, dialog close-on-outside-click/blur), `index.html` (search page, info popups, results, footer with paths and the three index buttons), `help.html` (full guide), `issues.html`, `page.html`. |
| `app\static\pdfjs\` | Mozilla PDF.js 5.4 prebuilt viewer; opened as `viewer.html?file=…#page=N&search=terms&phrase=false`. Do not edit. |
| `config.json` | `roots`, `db`, `ocr`, `ocr_language`, `tesseract`, `open_command`, `port`, `extensions`. |
| `run.bat` | Starts the server: titled "PDF SEARCH SERVER", purple console, 100×37 window with 3000-line scroll-back; creates `.venv` on first run. |
| `tools\index.bat` | Command-line indexing (`--rebuild`, `--ocr`). |
| `tools\auto-index.bat`, `tools\install-auto-update-task.bat` | Unattended incremental update, logged to `auto-index.log`; the installer registers Task Scheduler jobs "PDFSearch update at logon" (5 min after logon) and "PDFSearch update 2-hourly" (from 08:00, interactive). Hannah sleeps overnight, so no nightly task. |
| `setup.bat`, `docs\INSTALL-ON-A-NEW-PC.txt` | One-click setup on a new machine: installs Python via winget if absent, discards copied `.venv`/`index.db` (after confirmation if an index exists), rebuilds the environment, asks for the PDF folder and the index folder (synced folders — OneDrive, Google Drive, Dropbox, iCloud — are refused), offers Tesseract via winget, writes config.json, creates a desktop shortcut, registers the update tasks, starts the server. |
| `push.bat`, `tools\push.ps1` | Commit anything uncommitted (asks for a message) and push to GitHub from Windows. |
| `docs\THIRD-PARTY-LICENCES.txt` | Licence texts for the bundled components. |
| `README.md` | User documentation. |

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
shows "Issues (n)" when extraction problems exist, and Help.

Issues page: files grouped by cause (scanned/no text layer, encrypted,
corrupt, encoding/symbols, partial extraction, unknown), red = nothing
indexed, amber = partly; open/folder buttons; CSV export. Rows are replaced
whenever a file is re-examined, so the count falls as problems are fixed.

Console: one line per file actually processed (`HH:MM:SS [n/total] indexed
Name.pdf (p pages)`), start and summary lines; Werkzeug request logging is
silenced. MuPDF warnings (e.g. zlib errors in damaged streams) print but are
not failures.

## State of play

- First full index on Hannah completed 7 Nov 2026: 4,789 files. An OCR pass
  over the flagged files followed.
- Year rule was changed (file-name only) after the first index; a **Rebuild
  from scratch** is still needed to re-derive years for the whole collection.
- Automatic updates and the desktop shortcut are installed on Hannah. After
  the 7 Nov reorganisation the two Task Scheduler jobs must be re-registered
  once (`tools\install-auto-update-task.bat`) so they point at the moved
  `auto-index.bat`; the shortcut targets `run.bat`, which did not move.
- Not yet installed on the university laptop or Josh's PC.

## Conventions for future work

- Edit files in place on Hannah through the connected folder; Windows batch
  files must stay CRLF.
- Any new query feature: parser + `fts()` in `query.py`, verify against FTS5
  syntax, document in `templates/help.html` with a "try" example and in the
  syntax popup if it belongs at a glance.
- Template edits show on the next page load; `app.py`/`indexer.py` edits need
  the server restarted (close the console window, run `run.bat`). Do not
  restart while an index job is running unless the user agrees (interruption
  is safe: committed files are kept, the next update resumes).
- Never run a rebuild of the real index without asking.
- Keep the index out of synced folders everywhere.
- Test query or indexing changes against a small folder of synthetic PDFs
  before touching the real collection.
