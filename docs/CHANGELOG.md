# PDFSearch — change log

The version number lives in `app\version.py` and is shown
at the foot of every page, in the console banner and in `/status`.
Bump it with every change that is pushed and add a line here.
MAJOR.MINOR.PATCH: MAJOR = the index must be rebuilt or the config rewritten;
MINOR = a new feature; PATCH = a fix or a cosmetic change.

## 2.0.0 — 23 December 2026

Asked for by Adam, who gave it the number 2.0.0 for how much it changes. It was published an hour earlier as 1.13.0;
the program is the same. **The index and the query language are unchanged: nothing has to be rebuilt**, and the
settings are read as they are.

- **Setup checks for every component PDFSearch runs on, and installs the ones that are missing.** `PDFSearch-SETUP.bat`
  now hands that to the new `tools\install-components.ps1`: Python 3.11 or later (with winget where Windows has it,
  otherwise the installer from python.org, whose signature is checked), the environment, Flask and PyMuPDF (pip),
  Tesseract OCR if wanted (winget, otherwise the Tesseract project's installer, checked against a SHA-256); SQLite's FTS5,
  PDF.js and Edge are checked. It ends with a table of what was found, what was installed and what is missing, and
  stops if something needed is not there. Until now a computer without winget was told to install Python by hand.
- **Fixed: on a new Windows, PDFSearch could not start after Setup.** PyMuPDF needs Microsoft's Visual C++ runtime,
  which a computer has only once some other program has brought it. Found by trying the release in Windows Sandbox
  (`ImportError: DLL load failed while importing _extra`). Setup now sees this and puts the runtime into the
  program's own environment (the `msvc-runtime` package), which needs no administrator rights.
  `PDFSearch-SETUP.bat /check` shows the table and changes nothing. Nothing needs administrator rights.
- **Setup can run without questions** (`PDFSEARCH_SETUP_PDFS`, `_INDEX`, `_OCR`, `_NOSTART`), so that a release can be
  tried on a clean computer in Windows Sandbox: `tests\sandbox\Start-Trial.ps1` does that (`docs\RELEASING.md`).
- **Six themes, chosen on the Settings page under *Colours*:** plum and yellow (as before), midnight and amber, forest
  and lime, claret and apricot, lagoon and coral, graphite and yellow. Each has a light and a dark form. Kept by the
  window or browser, as the reading choices are.
- **The index has a page of its own, *Index*, in the bar at the top immediately to the left of Settings.** It was a
  section of the Settings page. How the index stands, how its last update went, the three buttons and where things
  are. *more on the Index page*, at the foot of the Search page, goes there.
- **The sections of the Settings page and of Help fold.** All are shut when PDFSearch starts (on Settings, with how each
  stands still showing); a click on a heading opens one; *Expand all | Collapse all* are at the top. They stay as left
  while the window is open. A link to a section, in the contents of Help or from another page, opens it.
- ***Return to top*** at the foot of each section of Settings and of Help.
- **Fixed: in Help, the heading *The pane: page text, or the PDF* did not show** (since 1.12.0): its anchor had the name
  of the pane itself and took its styles. It is `help#reading-pane` now.

## 1.12.2 — 23 December 2026

- **The program folder has PDFSearch's icon in Explorer, on every computer.** `PDFSearch-RUN.bat` calls the new
  `tools\set-folder-icon.bat` when the folder has no `desktop.ini`: it writes one naming `images\PDFSearch.ico` by a path
  relative to the folder, and marks the folder read-only, which is what makes Windows read it (files in it can still be
  changed). `desktop.ini` stays out of git, since Windows rewrites it; run the script by hand to put the icon back. The
  release carries the script. Nothing in how the program works has changed.

## 1.12.1 — 23 December 2026

- **PDFSearch has a licence: the GNU Affero General Public License v3.0** (chosen by Adam), the one PyMuPDF is used under.
  The full text is in `LICENSE`, which the release carries; named at the foot of every page, in Help and in the README.
  Nothing in how the program works has changed.

## 1.12.0 — 23 December 2026

PDFSearch brought up to the standard of Qualcite 6.3.0 (asked for by Adam). **The index and the query language are
unchanged: nothing has to be rebuilt.**

- **A window of its own.** `PDFSearch-RUN.bat` opens PDFSearch in a window without tabs, address bar or console
  (Microsoft Edge in app mode, with a profile of its own). Closing the window stops it, but never while the index is being
  worked on: then it stops when that is done. Started again, it brings its window forward. Where Edge is not found, the
  browser as before. `PDFSearch-RUN.bat console` is the start as it was. The window keeps its own recent searches and
  reading choices, so they begin empty.
- **A new look, PDFSearch's own:** a plum band holding the query, highlighter yellow for the page in hand and the words
  found, results on plain paper between thin rules. − and + at the top make the pages smaller or larger. Light and dark.
- **A Settings page** in place of the dialog, and of editing `config.json`: the folders (type or *Browse*), the state of the
  index and how its last update went, automatic updates included, OCR with *Test OCR now*, and how a hit is shown.
- **Requests made by other websites are refused.** Until now a page of any website open in the same browser could have
  PDFSearch delete and rebuild its index. *open in app* and *show in folder* no longer answer to a plain link.
- **Stop** ends an index job after the file in hand; the next update carries on. A progress bar, on every page.
- **The words of the pages are in `app\ui\wording.txt` and Help in `app\ui\help.txt`**, which can be edited in Notepad.
  Help rewritten in shorter pieces, with *Starting and stopping*, *Settings* and *If something goes wrong* added.
- **A release for people who only use PDFSearch:** `tools\make_release.py` builds a zip without any development file, and
  GitHub tests and publishes one for each new version (`docs\RELEASING.md`).
- Put right: a folder typed into `config.json` with single backslashes no longer stops the program; another program on port
  5055 is no longer taken for PDFSearch; two quick presses of *Update index* start one job; an update refused because
  the automatic one is running is said as that, not as a failure.
- The Search link goes back to the last results. A search that finds nothing suggests what to try.
- Setup no longer offers Windows Terminal, which only the console start uses. The shortcut has PDFSearch's icon.
- For development: `tests\test_app.py`, `tests\browser_check.py`, `docs\DESIGN.md`; `CLAUDE.md` cut down to what a session
  needs, its history in `CLAUDE-log.md`.

## 1.11.3 — 15 December 2026

- `CLAUDE.md`: a version pushed by a Claude session is deliberately untagged (Adam's
  decision); the commit message carries the number. Versions from 1.11.0 have no tag.
  Documentation only.

## 1.11.2 — 15 December 2026

- `config\config.json.broken-2026-11-14` removed from the repository (asked for by Adam).
  It was a copy of Hannah's configuration from 14 November, kept aside when a second index
  folder typed with backslashes had made the file unreadable; the push script's
  `git add -A` had swept it into 1.10.14. The update removes it from each computer too.
- `.gitignore` keeps out any copy kept beside the configuration (`config/config.json.*`),
  so a backup of this kind cannot be committed again. Nothing the program does changed.

## 1.11.1 — 15 December 2026

- `CLAUDE.md` corrected: a session cannot push a tag (GitHub refused the one for 1.11.0
  through the session's connection), so tags are Adam's, as in Qualcite. 1.11.0 and this
  version are untagged. Documentation only.

## 1.11.0 — 15 December 2026

- **Development works the way Qualcite's does** (asked for by Adam). A Claude session
  attaches the GitHub repository, works and runs the tests in its own clone, and pushes
  `main`; every computer then gets the change with `PDFSearch-UPDATE.bat`. No computer's
  program folder is edited by a session any more, so the copy that is run is always a
  committed version. `PDFSearch-PUSH.bat` stays for a change made by hand. Written up in
  `CLAUDE.md` ("How development is done").
- `tools\Check-on-Windows.bat` (new): runs the tests on the computer in front of you and
  prints the version, the Python version, the commit and whether anything is uncommitted,
  to paste to Claude. Synthetic PDFs only. Not yet run on Windows.
- `PDFSearch-UPDATE.bat` (`tools\pull.ps1`) now says which version it went from and to,
  reminds you to restart the server, and says when this copy holds commits GitHub lacks.

## 1.10.14 — 15 December 2026

- Acknowledgements: gunicorn (MIT), which `server/remote_setup.sh` installs on the
  shared server copy, added to `docs\THIRD-PARTY-LICENCES.txt` (summary row, note
  and licence text) and to the table in Help > Acknowledgements and licences.
  Documentation only; no change to behaviour.

## 1.10.13 — 9 November 2026

- `PDFSearch-RUN.bat --min` starts the server window minimised:
  `tools\minimise-window.ps1 -Force` finds the window by title once it is visible,
  minimises it, checks that it stayed minimised (Windows Terminal re-shows the window
  while it is still starting) and retries for up to 15 s; `-Log` writes a trace.
  Needed because Windows Terminal ignores both `start /min` and a shortcut's
  "Run: Minimized", and the 1.10.12 detection of a minimised launching console
  never fired. `tools\install-desktop-shortcut.bat /min` writes a shortcut that
  passes `--min`; the plain shortcut is unchanged.

## 1.10.12 — 9 November 2026

- `PDFSearch-RUN.bat` re-opens itself in Windows Terminal when that is
  installed (the classic console cannot show links), and `app.py` then prints
  the address in the banner as a hyperlink (OSC 8), so Ctrl+click opens it.
  Without Windows Terminal nothing changes. `--no-wt` skips the hand-over.
  (First committed under the 1.10.11 tag; `version.py` bumped afterwards.)
  The launcher looks for `wt.exe` at the WindowsApps alias and then on PATH.
- `tools\minimise-window.ps1`: when the launcher's own console is minimised (a desktop
  shortcut set to "Run: Minimized") the Windows Terminal server window is minimised
  too, since Windows Terminal ignores `start /min`. (Did not work; replaced in 1.10.13.)
- `PDFSearch-SETUP.bat` step 5 offers to install Windows Terminal (per-user, via
  winget) when `wt.exe` is absent, as it does for Tesseract; declining or failing
  changes nothing.

## 1.10.10 — 8 November 2026

- `tools\sync-pdfs.ps1`: the VM's file list is now read as UTF-8
  (`[Console]::OutputEncoding`); PowerShell was decoding it in the console
  code page, so the 29 accented names never matched and were re-sent, and
  their garbled forms "deleted" (a no-op), on every run. A run may no longer
  delete more than 5% of the VM's files (above 20) in one go, so a mis-read
  listing cannot empty the mirror.

## 1.10.9 — 8 November 2026

- `tools\sync-pdfs.ps1`: when files are to be copied, the first three are
  listed with the reason (not on VM / size / modified time), so a surprising
  decision can be read off the screen or the log.

## 1.10.8 — 8 November 2026

- `tools\sync-pdfs.ps1`: the modified-time comparison used an epoch that
  PowerShell had shifted to local time, so every file looked changed and each
  run re-sent the whole collection; the epoch is now built as UTC. A run with
  nothing new now reports "0 to copy" and finishes in seconds.

## 1.10.7 — 8 November 2026

- Indexer: OCR now counts as "tried" only when Tesseract is actually
  installed. Before, an OCR run without Tesseract (the VM's first pass; or
  **Update with OCR** on a PC without it) silently returned no text and
  filed every scanned file as *No recoverable text* (`no_text`), which later
  OCR runs never revisit, so installing Tesseract afterwards changed nothing.
  Rows already filed that way are reset by the new
  `tools\reset-ocr-issues.py`; then **Update with OCR**.

## 1.10.6 — 8 November 2026

- `server\server_bootstrap.sh` no longer refuses port 8095 because
  PDFSearch's own gunicorn (started by `remote_setup.sh`) is listening on it:
  the port check now reads the owning process and accepts gunicorn. First
  successful bootstrap on the VM, 8 Nov 2026: Apache proxy, password, Tesseract.

## 1.10.5 — 8 November 2026

- `tools\sync-pdfs.ps1`: files whose names contain non-ASCII characters are
  sent one by one with `scp` instead of in the `tar` batches, because Windows'
  `tar.exe` reads its list file in the system code page and could not find
  them (`tar: : Couldn't visit directory` on the first full mirror). ASCII
  names still travel as tar streams. `tools\deploy.ps1` announces the silent
  staging step.

## 1.10.4 — 8 November 2026

- Snippet-in-focus outline made reliable. The indexed text can hold a soft
  hyphen (U+00AD) where the viewer's text layer has a plain hyphen, which
  stopped the whole snippet matching, and the old fallback (the snippet's
  first 40 characters) found a stretch with no search term in it. Now one
  routine, `focusSnippet()` in `base.html`, serves the page text and the
  viewer: both texts are reduced to letters and digits (NFKC, lower-case)
  before comparing, and when the whole snippet is not found each marked term
  is located with twelve (then four) characters of context either side. The
  snippet travels with its marks (`markedText()`, ⟦ ⟧ around each term) in
  `?snip=` and `paneSnip`.

## 1.10.3 — 8 November 2026

- New `tools\install-desktop-shortcut.bat`: puts (or refreshes) the desktop
  shortcut `PDFSearch.lnk` → `PDFSearch-RUN.bat` without running setup, which
  was the only place it was created and would have discarded the index.
  `PDFSearch-SETUP.bat` now calls it. Run it once on Hannah, whose shortcut
  still pointed at the launcher's pre-7-November name.

## 1.10.2 — 8 November 2026

- VM deployment: `tools\sync-pdfs.ps1` no longer uses the SSHFS drive
  (`robocopy /MIR` onto it hung after one file). It now lists the VM's
  `~/PDFs` over ssh, compares size and modified time with the collection,
  sends new and changed PDFs as `tar` streams through `ssh` in batches of 250
  (Windows' built-in `tar.exe`/`ssh.exe`) and deletes VM-only files.
  `remote_setup.sh` mends a `config.json` written with the first template's
  `/home/attaylo` paths (the home folder is `/home/unimelb.edu.au/attaylo`).
  Documentation to match.

## 1.10.1 — 8 November 2026

- The snippet-in-focus outline is heavier (3 px, 2 px off the mark, rounded)
  and now also drawn in the PDF viewer: `outlineSnippetInViewer()` in
  `base.html` finds the snippet in the page's text layer (whitespace dropped
  on both sides; first half, then first 40 characters as fallbacks) and
  classes the PDF.js highlights inside it `.focus`, with a style injected into
  the viewer document using the page's `--accent`. The snippet travels in the
  `paneSnip` variable rather than the URL, so `app.py` is unchanged.

## 1.10.0 — 8 November 2026

- **The snippet in focus.** When a hit opens the page text, the matches
  inside that hit's snippet are outlined in the accent colour (`mark.focus`)
  on top of the usual marking, and scrolled into view. `openFromLink()`
  appends `?snip=` (the snippet's text) to the page-text URL; the script in
  `page.html` finds the slice in the page text with whitespace collapsed
  (falling back to its first half) and classes the marks inside it. The PDF
  viewer is unchanged: its highlighting is PDF.js's own find.

## 1.9.1 — 8 November 2026

- Whole-page zoom now shows the whole page: PDF.js's find was scrolling the
  first highlighted match into view after the page had opened, leaving a
  page-fit view part-way down the page. `holdWholePage()` in `base.html`
  re-seats the page at its top each time the find controller reports, for the
  first four seconds after the viewer loads, and stops at once on a wheel,
  key or click inside the viewer.

## 1.9.0 — 8 November 2026

- **Settings › PDF zoom.** How the built-in viewer sizes the page when it
  opens in the pane: *Suit the split* (the default: the whole page, fitted
  exactly, in the vertical split; PDF.js's automatic zoom in the bottom pane),
  *Whole page*, *Page width* or *Automatic*. Kept in `localStorage` as
  `pdfsearch.zoom`. `/view/<doc>/<page>` accepts `zoom=page-fit|page-width|auto`
  and passes it to the viewer's URL hash; `openPane()` adds it (`withZoom`,
  `paneZoom`) only when the viewer is loaded into the pane, so a PDF opened in
  its own tab keeps PDF.js's default. `app.py` changed: restart the server.

## 1.8.0 — 8 November 2026

- **Vertical split: the pane stays open while results are displayed.** With
  the pane set to "beside the results", it opens with the first hit as soon as
  a result list loads; collapsing a document (Left arrow, a click on the
  row, *collapse all*) or pressing Escape blanks it rather than closing it, a
  click outside leaves it alone, and only its own *close* button dismisses
  it (the next hit brings it back). Switching the setting to
  "beside" with results on screen opens it at once. The bottom pane, and the
  narrow-window fallback below 820px, keep the come-and-go behaviour.
  `closePane(force)` / `blankPane()` / `panePersistent()` / `openFirstHit()` in `base.html`.

## 1.7.0 — 8 November 2026

- **Keyboard navigation of the results.** With the focus on a snippet or a
  file name, Down / Up move from snippet to snippet and, past the last snippet
  of a document, on to the next document: its first snippet if it is expanded,
  otherwise its file name (which stays collapsed); Up mirrors this. Right
  expands the current document (on an expanded file name it moves to the first
  snippet); Left collapses it and returns the focus to the file name. Each
  snippet the cursor lands on opens in the pane as a click would, after a
  120 ms pause so that a held key does not load a page per repeat; a collapsed
  file name previews its first hit page without unfolding. The focused row is
  tinted (`--surface-2`) and the snippet link is now a block so its focus ring
  is one box. The hit-opening part of the click handler in `base.html` became
  `openFromLink()`, shared with the keyboard code in `index.html`. Documented
  under Help › Reading the results.

## 1.6.0 — 8 November 2026

- **Shared instance on the UniMelb research VM** at
  `https://ataylor.apps.cloud.unimelb.edu.au/pdfsearch/` (password-protected).
  New `server\` folder (`remote_setup.sh`, `server_bootstrap.sh`,
  `auto-index.sh`, `config.server.json`, `README-SERVER.md`),
  `PDFSearch-DEPLOY.bat` + `tools\deploy.ps1` to put it there, and
  `tools\sync-pdfs.ps1` / `sync-pdfs.bat` / `install-sync-task.bat` to mirror
  the OneDrive collection onto the VM every two hours through the SSHFS drive.
  The VM indexes its own copy of the PDFs at half past every hour.
- New config key `"server": true` (VM only): the *open in app* / *show in
  folder* buttons disappear and `/open`, `/reveal`, `/open-path` answer 404,
  since they would act on the server's desktop; the Issues page offers *view*
  instead. The help page says so.
- `config.json` accepts `~` at the start of `db` and `roots` (expanded to the
  user's home folder by `load_config`); the VM's template uses it.
- The program now works under a URL prefix (`SCRIPT_NAME=/pdfsearch` behind
  Apache): the viewer redirect and the `/status` polling used absolute paths and
  now go through `url_for`. No change on Windows.

## 1.5.3 — 8 November 2026

- Header: the Settings link no longer has a hover tip (it described only the
  first setting).

## 1.5.2 — 8 November 2026

- Settings: wording ("Hover over a setting for details").

## 1.5.1 — 8 November 2026

- Settings dialog reorganised: one row per setting, a short label and a
  dropdown ("Pane position", "Hit opens as"); the fuller explanation is a
  hover tip on the row.

## 1.5.0 — 8 November 2026

- Settings: a second choice, the view a clicked hit opens first — page text
  (the default) or the PDF viewer. Kept in `localStorage` as
  `pdfsearch.view`. The bar's swap between the two for the open paper, and
  the hit row's "page text" link, work as before.

## 1.4.4 — 8 November 2026

- Results: the title column is 20ch wide (was 30ch in 1.4.3, 40ch before).

## 1.4.3 — 8 November 2026

- Results: the title column is 30ch wide instead of 40ch, so the page/hit
  counts sit closer to the file name.

## 1.4.2 — 8 November 2026

- Results: the year column is gone, since the year is already part of the
  file name shown as the title. Sorting by year, the year filter and the
  year column in the CSV export are unchanged.

## 1.4.1 — 8 November 2026

- The console no longer opens with `SyntaxWarning: invalid escape sequence
  '\C'`: the docstring in `app\version.py` mentioned `docs\CHANGELOG.md`,
  which Python 3.12+ warns about in an ordinary string; it is now a raw
  string. Nothing else changed.

## 1.4.0 — 8 November 2026

- **Settings** link in the header, left of Help: choose whether the pane that
  shows page text or the PDF splits the window horizontally (below the
  results, the default) or vertically (down the right-hand half). The choice
  is kept in the browser's `localStorage` (`pdfsearch.split`), like the recent
  searches. In the vertical split the pane is resized by dragging its left
  edge; below 820px it falls back to the bottom pane.

## 1.3.5 — 8 November 2026

- Header: the PDFSearch title is now in the accent blue (`--accent`, the
  colour of the Search button), in both light and dark mode.

## 1.3.4 — 8 November 2026

- Search page: the empty-state heading above the example-query chips now
  reads "Query examples" instead of "Try a query".

## 1.3.3 — 8 November 2026

- Help page made fluid. It was capped at a fixed 110ch column (and prose at
  78ch) hugging the left of the window, so on a wide screen it occupied a
  narrow strip. The column now fills `main` (centred, up to `--content-max`)
  like the search page, and prose, notes and tables all span the whole
  column; the type scales gently with the window (14–17px). Below 1100px the long
  example queries may wrap inside their cell; below 560px the tables stack
  (query above meaning). Checked at 420, 760, 1000, 1280 and 1900px with
  no horizontal scroll.

## 1.3.2 — 8 November 2026

- `tools\diagnose-issues.py` no longer looks for a separately installed
  `qpdf` command: its structure check goes through pikepdf's
  `check_pdf_syntax()`, so pikepdf (one pip wheel, no administrator rights)
  is the only optional extra, and the script says how to install it when
  it is missing. Setup is deliberately unchanged: the program itself needs
  nothing new, and the licence texts that pikepdf's wheel would bring with
  it (MPL 2.0, qpdf, zlib, libjpeg-turbo, OpenSSL) are not worth carrying
  for a diagnostic that most installations will never run.

## 1.3.1 — 8 November 2026

- Documentation only: the README's "Extraction issues" and "Scanned PDFs
  (OCR)" sections describe the 1.3.0 behaviour; the licence summary
  (`docs\THIRD-PARTY-LICENCES.txt`), Help > Acknowledgements and the README
  name pikepdf (MPL 2.0, carrying qpdf, Apache 2.0), which is optional, not
  bundled and used only by `tools\diagnose-issues.py` when present.
- Handwritten pages in three files of the collection (Brooks2013,
  Sanbar2013 pp. 7–15, Duignan notes) were transcribed and the
  transcriptions embedded as invisible text layers, the remedy the Issues
  page now suggests for "No recoverable text".

## 1.3.0 — 8 November 2026

Extraction and OCR, after a file-by-file examination of the 28 entries on the
laptop's Issues page (none of which was corrupt or encrypted):

- OCR renders the page to a fixed pixel size (2,200 px on the long edge, and
  never below 200 dpi) instead of a fixed 200 dpi. Acrobat ClearScan files
  declare pages of about 90 × 130 pt, which at 200 dpi made a 250-pixel image
  Tesseract could read nothing from (Foucault1977, Horner2015, Tacey2004).
- OCR is attempted on three kinds of page, not just text-less ones: pages with
  no text; image pages carrying only a residual line (a copyright or
  "downloaded from" stamp on a scan: Fullan2010b, Hill1995, Merson2000,
  Lingard2013c); and pages whose text extracts as symbols because the fonts
  have no usable Unicode mapping (Type 3 bitmap fonts, private-use encodings,
  CID fonts without ToUnicode: eleven files). The OCR text is kept when it
  yields more words than the extracted text; symbol text that OCR cannot
  better is dropped rather than indexed.
- "Update with OCR" revisits files flagged as symbol text as well as scans.
- The Issues classification no longer counts blank pages (no text, no image:
  e-book versos, dividers) or flat-coloured/blank scanned pages as faults;
  dot leaders in a contents page are no longer "symbols". Scanned / some
  pages image-only now mean "OCR has not been run over these pages"; a new
  type, **No recoverable text**, is recorded when OCR has been run and found
  nothing (handwriting, photographs). Of the 28 entries, 21 are expected to
  clear on the next "Update with OCR"; the other 7 are handwriting, blank
  pages or a screenshot and will move to that new group.
- `tools\diagnose-issues.py`: a read-only script that examines the files on
  the Issues page (structure, encryption, fonts and ToUnicode maps, page
  classes, a trial OCR) and gives a verdict per file.
- Tests: synthetic scans (one on tiny pages) and a blank-page file; the
  end-to-end test runs OCR over them when Tesseract can be found; unit cases
  for the quality test and the classifier.

The server must be restarted (`app.py` and `indexer.py` changed). No rebuild
is needed: run **Update with OCR** once to re-read the flagged files.

## 1.2.1 — 8 November 2026

- The query box has a dark 1.5px border when it does not have focus (it was
  a pale grey easily lost against the page); the blue ring on focus is
  unchanged.
- The collection-size lines were dropped from the empty state; the figures
  remain in the header.

## 1.2.0 — 8 November 2026

- Fix: "expand all" / "collapse all" did nothing (and jumped to the top of
  the page) unless an index job happened to be running, because the function
  was defined inside the indexing block of the template. Closing the PDF
  pane when its document is collapsed was lost the same way.
- Results: the year from the file name is shown in its own column; file names
  are no longer cut at 25 characters (the title column takes the width left
  over and shortens with an ellipsis only when it must); "open in app" and
  "show in folder" appear when a row is hovered, focused or open instead of
  on every row (always shown on narrow/touch screens); the stray collapse
  caret at the right of each row is gone.
- Empty state: before the first search the page shows the collection size,
  six example queries as clickable chips, and the recent searches.
- The FTS5 expression moved out of the middle of the summary line into a
  "query as sent" disclosure at its end. Counts in the header, the empty
  state, the rebuild popup and the Issues page use thousands separators.
- Typography and accessibility: result rows use px sizes consistent with the
  rest of the page (14px/13px instead of 10pt/9pt); a visible 2px focus ring
  for keyboard users on every control; the year inputs are plain numeric
  text boxes (no spinners); the red/amber severity dots on the Issues page
  carry text for screen readers and a tooltip, and that page gains a "when
  recorded" column.
- Dark mode: all colours are CSS tokens in `base.html`, with a
  `prefers-color-scheme: dark` set, so the pages follow the system theme.

## 1.1.3 — 8 November 2026

- An index lock left behind by a process that no longer exists (the server
  window closed during a run, a crash, a reboot) is taken over at once
  instead of blocking **Update index** for six hours.

## 1.1.2 — 8 November 2026

- Version number introduced (`app\version.py`), shown in the UI, the console
  banner and `/status`; this file started.
- Fluid layout: the page fills the window up to 1600px instead of a fixed
  900px column, with side gutters that scale with the window; below 820px
  the result rows wrap, "search within" takes its own line, the footer paths
  stack and the popups go full-width; below 560px the Search button drops
  under the query box. The Issues and Help tables wrap on narrow screens.
- The "clear search results" button is now "Clear".
- `PDFSearch-PUSH.bat` uses the version as the commit message and tags the
  commit with it.

## Earlier (unnumbered)

Everything up to the 8 November 2026 work on the laptop — indexing, OCR,
the query language, the Issues page, sorting, "search within these results",
the lock file, log rotation, tests — is summarised under *State of play* in
`CLAUDE.md`. Treat it as 1.1.1.
