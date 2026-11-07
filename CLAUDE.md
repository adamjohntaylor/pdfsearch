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
  Layout (since 7 Nov 2026): the root holds only the three hand-launched
  batch files (`PDFSearch-run.bat`, `PDFSearch-setup.bat`,
  `PDFSearch-push.bat`), `CLAUDE.md`, `config\` (holding `config.json` and `config.example.json`)
  and `index\` (the index files); code is in `app\` (with `templates\` and `static\`), helper
  scripts and `PDFSearch-requirements.txt` in `tools\`, the README, notes,
  licences and the file inventory in `docs\`. **`docs\FILES.md` is the
  authoritative list of every file, what it does and where it lives — read it
  before touching the layout, and update it whenever a file is added, moved
  or renamed.** `indexer.py` resolves `config\config.json` and a relative `db`
  against `ROOT` (the parent of `app\`); the `tools\*.bat` files `cd` to
  `%~dp0..`.
- Repository: `https://github.com/adamjohntaylor/pdfsearch` (private; branch
  `main`). Pushes must be run from Windows, where Git Credential Manager
  holds the GitHub login; the Linux shell Claude uses on Hannah can commit
  but not authenticate. Adam double-clicks `PDFSearch-push.bat` (runs
  `tools\push.ps1`: commits anything uncommitted after asking for a message,
  then pushes). `.gitignore` excludes `.venv`,
  `index\`, logs, `config\config.json` (template: `config.example.json`
  beside it) and `.claude/`.
- Collection: `O:\Nota Bene\PDFs` (OneDrive; ~4,800 PDFs, flat folder, files
  named `firstauthorYEAR.pdf`, e.g. `Foucault2007.pdf`, suffixes like `2019a`).
- Index: `index\index.db` (`"db": "index/index.db"` in `config\config.json`;
  a relative path is resolved against the program root).
- Python 3.13 installed per-user via winget at
  `%LocalAppData%\Programs\Python\Python313`; `PDFSearch-run.bat`/`tools\index.bat` locate it
  there directly, without relying on PATH.
- Tesseract OCR is installed at `C:\Program Files\Tesseract-OCR` and named in
  `config\config.json`.
- URL: `http://localhost:5055/`. A hosts-file alias `pdfsearch` also exists;
  it shows "Not secure" in Chrome (only localhost/127.0.0.1 are exempt), so
  localhost is the recommended address.
- Planned further installations: the university laptop (own index of the
  same OneDrive collection) and Adam's son Josh's PC at Christmas, both via
  `PDFSearch-setup.bat`.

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
documents are all described, one row each, in **`docs\FILES.md`**.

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

- First full index on Hannah completed 7 Nov 2026 (4,789 files), followed by
  an OCR pass. A rebuild (needed after the file-name-only year rule) was
  started later that day and interrupted about halfway so the index files
  could be moved into `index\`; the next **Update index** resumes it.
- Automatic updates and the desktop shortcut are installed on Hannah. After
  the 7 Nov reorganisation the two Task Scheduler jobs must be re-registered
  once (`tools\install-auto-update-task.bat`) so they point at the moved
  `auto-index.bat`; the desktop shortcut must be recreated to target
  `PDFSearch-run.bat` (the batch file was renamed on 7 Nov).
- Not yet installed on the university laptop or Josh's PC.

## Conventions for future work

- Edit files in place on Hannah through the connected folder; Windows batch
  files must stay CRLF.
- Any new query feature: parser + `fts()` in `query.py`, verify against FTS5
  syntax, document in `templates/help.html` with a "try" example and in the
  syntax popup if it belongs at a glance.
- Template edits show on the next page load; `app.py`/`indexer.py` edits need
  the server restarted (close the console window, run `PDFSearch-run.bat`). Do not
  restart while an index job is running unless the user agrees (interruption
  is safe: committed files are kept, the next update resumes).
- Never run a rebuild of the real index without asking.
- Keep the index out of synced folders everywhere.
- When a file is added, moved or renamed: update `docs\FILES.md`, this file,
  and the copy of this file in the Claude project knowledge.
- Test query or indexing changes against a small folder of synthetic PDFs
  before touching the real collection.
