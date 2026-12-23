# PDFSearch: how it is put together, and why

As of 1.12.0 (23 December 2026). The query language and the engine are older; what was brought over from Qualcite 6.3.0 is
marked *(Q)*, so that a lesson learned in one program can be looked up in the other.

## 1. In one look

```
PDFSearch-RUN.bat  ->  app/app.py --window  ->  pages at http://localhost:5055/, shown by Edge in app mode
                          |
                          |- search.py, query.py    a query -> FTS5 -> hits
                          |- indexer.py             PDFs -> index/index.db   (also run by Task Scheduler)
                          |- settings.py            config/config.json, the Browse box, the OCR test
                          |- wording.py             app/ui/wording.txt, app/ui/help.txt
                          `- window.py              the window; no connection of any kind
```

Everything is on one computer. The program listens on 127.0.0.1 only and makes no outgoing connection.

## 2. The index and the engine

- `indexer.py`: walks the folders; text by PyMuPDF, with Tesseract for pages that have none, for image pages with only a
  stamp, and for fonts that extract as symbols. A file is read again only when its size or time has changed. The year is
  the first four-digit year in the file name, never the PDF's own date.
- SQLite: `docs`, `pages`, `fts_stem` and `fts_exact` (two FTS5 indexes), their vocabularies with positions, `issues`,
  `meta` (`last_indexed`, `rebuild_started`, and since 1.12.0 `last_run`: how the last run went, whoever started it).
- `query.py`: parser -> tree -> FTS5 expression. Binding, tightest first: `w/N` and `pre/N`, `NOT`, `AND`, `OR`.
- `search.py`: `pre/N` is fetched as NEAR and then checked exactly from token positions. BM25; hits grouped by document.
- **One run at a time**, by `index/index.lock` (process number and start). A lock whose process is gone is taken over.
- **A folder out of reach does not empty the index**: nothing is removed when a folder cannot be seen.
- **Stop** (1.12.0): the page sets a mark; the run ends after the file in hand (`indexer.Stopped`), records itself and gives
  the lock back. It was needed because closing the window no longer ends a run, as closing the console did.

## 3. A window of its own *(Q, section 23)*

- `PDFSearch-RUN.bat` starts `pythonw app\app.py --window` and ends: no console. `window.py` finds Edge and starts it with
  `--app=`, a profile of PDFSearch's own (`%LOCALAPPDATA%\PDFSearch\window`) and the switches that keep the profile from
  signing in.
- **Closing the window stops the program, never while the index is being worked on** (`watch_window`).
- **A second start** asks the port (`/ping`), shows the window that is there, and ends. If another program has the port,
  the next is tried, up to ten; before 1.12.0 whatever answered on 5055 was taken for PDFSearch.
- **No Edge:** the browser, and a box that stops the program when OK is pressed.
- **With no console nothing is seen**: what must be said is said in a box (settings that cannot be read, a missing package, no
  free port). `PDFSearch-RUN.bat console` is the start as it was, and shows the reasons.
- A link to a website is handed to the everyday browser (`/outside`, `https://` only).
- The window has its own `localStorage`, so its recent searches and reading choices are not the browser's.

## 4. Who may ask *(Q)*

A program on `localhost` can be reached by any page open in a browser on the same computer. `who_may_ask()` runs before
every request:

- the address asked must be one of this computer's own names (`localhost`, `127.0.0.1`, `[::1]`, and `pdfsearch`, which
  some of Adam's hosts files give it). This stops a website whose name has been pointed at 127.0.0.1;
- anything but a GET must come from our own pages: `Sec-Fetch-Site`, or `Origin` where the browser does not send that.

So **whatever does something is a POST**. *open in app* and *show in folder* were GETs until 1.12.0. On the server copy the
first rule is Apache's business (it gives the program its own address), and the second holds.

## 5. Settings

`config/config.json` had to be edited by hand, and a folder typed with single backslashes stopped the program on 14
November. Now the Settings page writes it (`settings.py`): whole, through a temporary file, the one before kept as
`config.json.bak`, unknown keys kept. A file with that very slip in it is read as it was meant.

- A new folder must exist; one already listed may be out of reach. One folder may not be inside another.
- The Browse box shows folder names and counts PDFs; it opens nothing.
- **Test OCR now** draws a page with known words and has Tesseract read it by the same road a scan takes.
- How a hit is read is `localStorage`: `pdfsearch.split` (`below`, `side`), `.view` (`text`, `pdf`), `.zoom` (`split`,
  `page-fit`, `page-width`, `auto`), `.size` (the − and +).

On the server copy (`"server": true`) the folders and OCR are shown and cannot be changed.

## 6. The words *(Q, section 20)*

`wording.py` reads the two files again whenever they have changed. `W('name')` gives HTML, `Wt('name')` plain text for a
`title`. A name with no entry shows in square brackets. Help has two things of its own: `{try}` in a table row, which makes
a link that runs the query, and `[help.<id>.text-on-server]`. How to edit them: `docs/HOWTO-wording.md`.

## 7. The look

**Qualcite's principles** (Q, section 22): one scale of sizes; colour only for what is pressed and for how a thing stands;
few lines; one bar at the top; explanations behind an i.

**PDFSearch's own appearance** (Adam, 23 December 2026: "PDFSearch requires its own look in terms of colours and
appearance"):

| | PDFSearch | Qualcite |
|---|---|---|
| Ground | a plum band at the top holding the query, near-white paper under it | light grey, white cards |
| Signature | highlighter yellow: the page in hand, the Search button, the words found | blue |
| Results | straight on the paper between thin rules | cards |
| Corners | square (4 px) | round (10 px) |

The plum is the server window's, which it has had from the start; the yellow is under the lens of its icon. Green, amber and
red say only how a thing stands. All of it is tokens in `app/static/app.css`, with a second set for the dark scheme.

- **Themes** (1.13.0, asked for by Adam). Plum and yellow is PDFSearch with no theme named. Five more (`midnight`, `forest`,
  `claret`, `lagoon`, `graphite`) are blocks of the same tokens under `:root[data-theme="..."]`, light and dark. Each was
  derived from the plum one: every colour keeps its luminance, so every contrast that held still holds, and takes the
  theme's hue; `--pen` and `--mark` were then chosen by hand. The green, amber and red of standing are the same in all.
  The choice is `pdfsearch.theme` in `localStorage`, as the reading choices are; `base.html` puts it on `<html>` before
  anything is drawn. A new token needs a value in every block. `tests/browser_check.py` measures the contrast of every
  word in every theme, light and dark. The PDF.js viewer and the icon are not themed.
- **The sections of Settings and of Help fold** (1.13.0): each is a `<details class="card">`, shut until opened; on
  Settings the pill that says how a thing stands is in the `<summary>`, so it shows either way. One piece of `app.js`
  serves both pages. Which are open is kept in `sessionStorage` (`pdfsearch.open:` and the page's path): saving loads
  the page again and must shut nothing, but a new start begins with all shut. A link to a section or to a heading
  inside one (`settings#ocr`, `help#keyboard`) opens it. *Expand all | Collapse all* and *Return to top* are the macros
  `fold_all()` and `to_top()` in `base.html`. Cost: the browser's Ctrl+F does not find words in a shut section.
- **The Index page** (1.13.0; `the_index.html`, `/index`, `index_page()`) was the index section of Settings. Its words are
  `index.page.*` in `wording.txt`. A button of the index pressed there comes back there (`back_to()`).
- **An id in Help must not be an id the stylesheet styles.** `{#pane}` took the styles of the reading pane and the
  heading did not show, from 1.12.0 until `tests/browser_check.py` found it in 1.13.0.

- **The size buttons** set `--z`, used as CSS `zoom` on the bar, the band, `main`, the foot and the pop-ups, not on the
  document: the pane's place is worked out from the window, and must not grow with the page. So the pane is outside `main`.
- **The pane** is placed by `--pane-w`, `--pane-h` and `--top-h` (measured), so dragging and resizing change one number.
- **The snippet in focus**: `focusSnippet()` in `app.js` compares letters and digits only, since the index has soft hyphens
  where PDF.js has hyphens.

## 8. The checks

| | What | Where it runs |
|---|---|---|
| `tools/test_pdfsearch.py` | the parser, extraction, OCR, indexing, searching | anywhere |
| `tests/test_app.py` | who may ask, the pages, the words, settings, the index job, the window, the release list | anywhere; the window with a stand-in for Edge, so not on Windows |
| `tests/browser_check.py` | the pages in Chromium: pane, keyboard, size, widths, contrast in both schemes | where Playwright is |
| `tests/window_on_windows.py` | `PDFSearch-RUN.bat`, the Edge window, a second start, closing it | GitHub's Windows machine, before every release |
| `tools/make_release.py --check` | the zip, unzipped elsewhere, used from nothing to a search | GitHub, for every release |

All on invented PDFs, in a temporary folder.

## 9. Known limits

- Find, print and back in the window are by keyboard only.
- *open in app* cannot give Windows the page.
- A run stops between files: a long scan being read by OCR is finished first.
- A PDF opened "in tab" from the window opens in an ordinary Edge window of the same profile.
