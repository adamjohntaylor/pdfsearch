# CLAUDE.md — PDFSearch (hub)

Guidance for Claude when working on this project. Revised 23 December 2026 (1.12.0; a line added in 1.13.0), when it was cut down to what a
session needs at the start; how things came to be is in `CLAUDE-log.md`.

**PDFSearch** is Adam's local, dtSearch-style full-text search of his PDF collection: Boolean, phrase, wildcard and
proximity queries (`w/N`, `pre/N`), a hit opening at its page with the words marked. Python (Flask, PyMuPDF), SQLite
FTS5, PDF.js; Tesseract for scans.

**Owner:** Dr Adam Taylor, Faculty of Education, The University of Melbourne. Claude.ai Project: "PDFSearch Server".

## Read order

1. This file.
2. `docs/DESIGN.md`: how the program is put together and why. **Read it before changing `app/`.**
3. `docs/FILES.md`: every file, one row each. Update it when a file is added, moved or renamed.
4. `CLAUDE-log.md`: status and decisions, newest first; add a row, never overwrite one.
5. For the server copy, `server/README-SERVER.md`; for a release, `docs/RELEASING.md`; for a Mac, `mac/README-MAC.md`.

## Where it runs

| Computer | Program | Collection |
|---|---|---|
| Hannah (Adam's PC) | `D:\Users\adam\Utilities\pdfSearch` | `O:\Nota Bene\PDFs` |
| University laptop `UWL-5CG6363DTP` (managed, standard user) | `C:\Users\attaylo\Utilities\PDFSearch` | `V:\PDFs` |
| Researcher desktop `rcp-w11rd-9q40c` | `C:\Users\attaylo\Utilities\PDFSearch` | the same OneDrive folder; runs the mirror to the VM |
| Research VM `rs-l-e4ji5i` (Linux, shared copy) | `~/pdfsearch` | `~/PDFs`, a mirror; https://ataylor.apps.cloud.unimelb.edu.au/pdfsearch/ |
| Josh's Mac | planned, by hand or from the release zip | his own |

About 4,800 PDFs named `firstauthorYEAR.pdf`. The index (1.7 GB) is `index\index.db` in the program folder.
GitHub: `https://github.com/adamjohntaylor/pdfsearch` (private, branch `main`).

## How development is done (from 1.11.0)

The same way as Qualcite (Adam, 15 Dec 2026). GitHub is where the program is changed; a computer only pulls.

1. A session attaches the repository with push access, clones it and stays on `main`. No forks, no branches.
2. It works and tests there: `pip install -r tools/PDFSearch-requirements.txt`, then `python -B
   tools/test_pdfsearch.py` (the engine), `python -B tests/test_app.py` (everything round it) and, for a change to a
   page, `python -B tests/browser_check.py --shots FOLDER` (Playwright), and it looks at the pictures. The clone is
   Linux: batch files, PowerShell, the Edge window and Task Scheduler are **not** exercised there. Say so.
   A change to Setup or to `tools\install-components.ps1` is tried on a clean Windows with
   `tests\sandbox\Start-Trial.ps1` (Windows Sandbox; `docs/RELEASING.md`), on a computer, by Adam or a session there.
3. It bumps `app/version.py`, adds an entry to `docs/CHANGELOG.md` and a row to `CLAUDE-log.md`, commits as
   `v1.12.0: note` and pushes `main`. **It makes no tag** (its connection cannot push one): GitHub makes the release and
   its tag from the new number (`docs/RELEASING.md`). Do not ask Adam to tag.
4. Adam runs `PDFSearch-UPDATE.bat` on each computer and starts PDFSearch again; for the VM, `PDFSearch-DEPLOY.bat` from
   an updated computer. For anything Windows-side he runs `tools\Check-on-Windows.bat` and pastes the result.

**A session does not edit a computer's program folder.** A connected folder is for reading only. If a copy is found with
uncommitted edits, tell Adam; do not build on them. A session never runs the program against the real index or collection.

## Rules

- **Never rebuild the real index without asking.** Never share one index between two hosts, or keep it in a synced folder.
- **Nothing may need administrator rights** (the laptop is managed).
- **The words of the pages are in `app/ui/wording.txt`, Help in `app/ui/help.txt`.** Adam edits them. New fixed words go in
  the file, asked for with `W('name')`; `tests/test_app.py` fails on a name with no entry and an entry nobody uses.
  Sentences made from counts stay in the templates.
- **The look is PDFSearch's own** (Adam, 23 Dec 2026): Qualcite's principles, not its colours. All of it is in
  `app/static/app.css`; use its tokens, never a colour in a template. Check at 420, 760, 1280 and 1900 pixels, light and dark.
- **Whatever changes something is a POST**, sent by our own pages; `who_may_ask()` in `app.py` refuses the rest. Do not
  weaken it, and do not make a GET do anything.
- **Every address through `url_for`**, so that the server copy's `/pdfsearch` prefix holds (tested).
- **Anything that acts on the computer** (opening files, folders, settings) goes behind `desktop_only()`, and must work on
  Windows, macOS and Linux through the helpers in `app.py`. A program started from Python needs `indexer.NO_WINDOW`, or
  Windows flashes a console.
- **Query language:** a change goes into `query.py`, Help (with a `{try}` example) and `PARSER_CASES` in
  `tools/test_pdfsearch.py`. Test on invented PDFs only.
- **What goes to other people is the release zip**, built from a list in `tools/make_release.py`. A new file a user needs
  must be added to that list. Development files never go in it.
- **Licence:** GNU AGPL v3.0 (Adam, 23 Dec 2026; `LICENSE`). A component whose licence does not allow that cannot be used.
- **Files:** `.bat`, `.cmd`, `.ps1` are CRLF and pure ASCII, shell scripts LF (`.gitattributes`). The root holds only what is
  started by hand on Windows; Mac files go in `mac/`, server files in `server/`.
- **Version:** PATCH for a fix, MINOR for a feature, MAJOR when the index must be rebuilt or the settings rewritten.
- The VM hosts other projects (QGIS on 80/443, PostgreSQL 5432, VNC 5901, Aristides 8090): do not touch them. The index is
  the full text of copyrighted papers: never open the server copy up.
- Keep the copies of this file and `docs/FILES.md` in the Claude Project up to date.
