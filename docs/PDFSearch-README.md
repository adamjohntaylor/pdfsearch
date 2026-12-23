# PDFSearch

A small dtSearch-style full-text search engine for a personal PDF collection.
It indexes every page of every PDF under the folders you nominate, and lets
you query the collection with Boolean, phrase, wildcard and proximity
operators. Clicking a hit opens the PDF **at that page, with the search
terms highlighted**.

Everything runs locally on your PC: Python, SQLite's FTS5 engine for the
index, and Mozilla's PDF.js for the viewer. Nothing leaves the machine. Since
1.12.0 it opens in a window of its own (Microsoft Edge without its tabs and
address bar); closing the window stops it.

## Installation (Windows)

Unzip the release (or copy the program folder) on the new PC (anywhere outside OneDrive or another
synced folder, e.g. `D:\Users\<you>\Utilities\pdfSearch`) and double-click
**`PDFSearch-SETUP.bat`**. It checks for the open-source components PDFSearch
runs on and installs the ones that are missing (Python 3.13; Flask and PyMuPDF
in the program's private Python environment; Tesseract OCR if you want it),
shows a table of what it found, asks which folder holds your PDFs and
where to keep the index, offers to install Tesseract OCR, writes
`config\config.json`, puts a PDFSearch shortcut on the desktop, registers the
automatic index updates and starts PDFSearch. `docs\INSTALL-ON-A-NEW-PC.txt`
has the same steps in plain language.

Day to day, the desktop shortcut (or `PDFSearch-RUN.bat`) starts PDFSearch in
its window. `PDFSearch-RUN.bat console` starts it with a console window, in the
browser at http://localhost:5055/. Click **Update index** to build the index
the first time; born-digital papers
index at a few files a second, and later runs are incremental, reading only
new or changed files.

The folders, OCR and how a hit is shown are chosen on the **Settings** page
(`docs\HOWTO-settings.md`); no file has to be edited. To set things up without
Setup, run `PDFSearch-RUN.bat`, which creates the Python environment on its
first run, and choose the folders there. The words on the pages can be changed
in two text files (`docs\HOWTO-wording.md`).

`tools\index.bat` does the indexing from a command window (`--rebuild`,
`--ocr`). To keep the index current automatically, double-click
`tools\install-auto-update-task.bat` once: it registers Task Scheduler jobs
that run an incremental update five minutes after you log on and every two
hours while the PC is awake (a run missed while it sleeps is simply skipped).
No administrator rights are needed; on a managed PC that refuses logon tasks
to standard users it falls back to a shortcut in your Startup folder and says
so. Output goes to `index\auto-index.log`.

## Query syntax

| Query | Meaning |
|---|---|
| `pastoral power` | both words on the same page (implicit AND) |
| `pastoral AND power`, `pastoral OR care` | explicit Boolean |
| `mentoring NOT coaching` | pages with the first but not the second |
| `"pastoral power"` | exact phrase |
| `leader*` | prefix wildcard: leader, leaders, leadership |
| `pastoral w/5 power` | within 5 words of each other, either order |
| `pastoral pre/5 power` | *pastoral* followed by *power* within 5 words |
| `(mentor OR coach) w/10 "pre-service teacher"` | groups and phrases as proximity operands |
| `a pre/3 b pre/3 c` | chains: each term follows the previous within 3 words |

Precedence, highest first: `w/` and `pre/`, then `NOT`, then `AND`, then
`OR`. Use parentheses to be explicit. Operators are case-insensitive;
search terms are always case-insensitive and accent-insensitive.

**Stemming.** With *stemmed* matching (the default) `mentor` also matches
mentors, mentored and mentoring, and `care` matches caring and cared.
Choose *exact words* to switch this off. Two separate indexes are kept, so
either mode is instant.

**Scope.** A page is the unit of retrieval: all the terms of a query must
fall on the same page, and proximity is measured in words on that page.
Words hyphenated across a line break are rejoined before indexing.

**Filters.** Results can be restricted by a substring of the folder path,
a substring of the file name, and a year range.

**File naming.** PDFSearch takes almost nothing from a PDF's internal
metadata, which is unreliable; it relies on the file name and the folder.
Name files *FirstauthorYEAR.pdf* (`Foucault2007.pdf`, `Smith2019a.pdf`):
the file name is the title shown in the results, the first four-digit
number in it (1800–2099) is the year used by the year filter and the CSV
export, and a consistent author spelling is what makes the filename filter
work as an author filter (`Foucault` → all his works). Themed sub-folders
under the root give the folder filter something to bite on. A file with no
year in its name is left out whenever a year range is set. The in-app Help
has the full statement of these conventions.

## Reading the results

Hits are grouped by document and ordered by relevance (BM25). Each page
hit shows a snippet with the matching words marked. Clicking the page
number or the snippet opens the PDF in the viewer at that page, with every
occurrence of the search words highlighted and the find bar populated so
you can step through them. *page text* shows the indexed text of that page
with matches marked, which is useful for OCR'd scans.

*open in app* launches the PDF in whatever program Windows uses for PDFs
(Nitro, if that is your default). Windows does not pass a page number
through this route; the in-browser viewer is the way to land on the page.
If Nitro accepts a page argument on its command line, set `open_command`
in `config\config.json`, for example
`["C:/Program Files/Nitro/Pro/14/NitroPDF.exe", "{path}"]`
(`{page}` is also substituted if you find a switch that takes it).

**Export CSV** writes the current result list (file, folder, title,
author, year, page, snippet, path) for use in Excel or NVivo.

## Extraction issues

Files that could not be indexed properly are listed under **Issues** in
the header (the link appears only when there are some): scans with no text
layer, files with many image-only pages, fonts that extract as symbols,
files where OCR has been run and found nothing (handwriting, photographs),
password-protected files and corrupt files. Blank pages, dividers and
flat-coloured scanned pages are not counted. Red means nothing usable was
indexed; amber means partly indexed. "Update with OCR" revisits the scans,
the image-only pages and the symbol-text files; encrypted and corrupt files
need to be repaired or replaced, after which the next update picks them up;
"no recoverable text" files need a transcription or a better copy. The list
exports to CSV, and `tools\diagnose-issues.py` examines the listed files in
detail (structure, fonts, a trial OCR) from a command window; its font
inventory and structure check need pikepdf, installed once with
`.venv\Scripts\python.exe -m pip install pikepdf`.

## Scanned PDFs (OCR)

Pages with no text layer are skipped unless OCR is enabled. Install
Tesseract (the UB Mannheim build for Windows is the usual choice), set
`"tesseract"` in `config\config.json` to its folder if it is not on your PATH,
then either set `"ocr": true` or click **Update with OCR**. OCR is run over
pages with no text, image pages whose only text is a stamp such as a
copyright line, and pages whose text extracts as symbols because the fonts
carry no usable Unicode mapping; each page is read at a fixed resolution
whatever its nominal size. OCR text replaces the extracted text only when it
yields more words. It runs at about one to three seconds a page, so expect a
long first pass over a scanned collection; the results are kept, so it is
only done once per file. Handwriting is beyond Tesseract; a transcription
can be embedded as an invisible text layer (as OCR tools do) and will then
be indexed like any other page.

## Files

```
PDFSearch-RUN.bat    start the server (the desktop shortcut points here)
PDFSearch-SETUP.bat  one-click installation on a new PC
PDFSearch-UPDATE.bat fetch the latest version from GitHub (how every computer gets a change)
docs\FILES.md        full inventory: every file, what it does, where it lives
config\config.json          folders to index, port, OCR settings (config\config.example.json is the template)
index\index.db       the index (created on first run; delete to rebuild)
app\app.py           Flask web application (search UI, viewer, export, reindex)
app\indexer.py       builds and updates the SQLite/FTS5 index
app\query.py         parser for the query language
app\search.py        runs queries, evaluates ordered proximity, groups results
app\templates\       HTML
app\static\pdfjs\    bundled PDF.js viewer
tools\index.bat      command-line indexing (--rebuild, --ocr)
tools\auto-index.bat / install-auto-update-task.bat   unattended update (2-hourly and at logon), no admin rights needed
PDFSearch-CLONE.cmd  the one file to give a colleague: clones from GitHub and offers to run setup
PDFSearch-PUSH.bat   commit and push a change made by hand on this computer (the exception since 1.11.0)
tools\Check-on-Windows.bat   run the tests here and print the result to paste to Claude
docs\                installation note and third-party licence texts
```

## Limitations worth knowing

Proximity does not cross page boundaries. Hyphenation repair is heuristic.
`NOT` is binary (`a NOT b`), as in FTS5; a leading `NOT` is rejected.
Very common words are not stop-listed, so `the w/2 of` will match almost
everything. The viewer's highlighting is a plain substring search for the
query words and their stems, so with stemming on it may occasionally mark
a word that the index matched for a different reason, or miss an irregular
inflection; the page itself is always the right one.

## Licence

Copyright (C) 2026 Adam J. Taylor. PDFSearch is free software: you can
redistribute it and/or modify it under the terms of the GNU Affero General
Public License, version 3.0, as published by the Free Software Foundation. It
is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. The full text is in `LICENSE`, in the program folder. The
components below keep their own licences.

## Acknowledgements

PDFSearch is glue around Python, Flask, PyMuPDF (AGPL v3), SQLite FTS5,
Mozilla's PDF.js (Apache 2.0) and, optionally, Tesseract OCR (Apache 2.0).
`tools\diagnose-issues.py` will also use pikepdf (MPL 2.0, carrying the qpdf
library, Apache 2.0) if it has been installed by hand; it is not bundled,
not installed by setup and not needed to run the program.
See `docs\THIRD-PARTY-LICENCES.txt` for the licence texts, or Help >
Acknowledgements in the app.
